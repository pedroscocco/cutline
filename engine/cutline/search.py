"""Bounded, rule-first station-pair planner with rider preferences.

1. Cycle-only option (GraphHopper).
2. Candidate stations within ``max_access_min`` cycling of each end, skipping
   stations whose lines can never carry this bike under the rule pack.
3. Choose station pairs two ways (fast pairs and low-cycling pairs) so a
   "least cycling" rider still gets options that are slower than cycling.
4. Fetch concrete departures in parallel. If the timetable source cannot answer
   (e.g. beyond its horizon), estimate from the same weekday's timetable and
   label the result *estimated*.
5. Evaluate every leg and interchange. Definite NOT_ALLOWED goes to ``blocked``
   with the reason; UNKNOWN stays visible with a warning and its best guess,
   ranked below confirmed options; it is never presented as allowed.
6. Group options by route, rank by the rider's preference, attach live line
   status and station facility facts.
"""

from __future__ import annotations

import functools
import math
import time as _time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, time as dtime, timedelta

from . import timetable
from .adapters import cycle_graphhopper as gh
from .adapters import darwin
from .adapters import tfl
from .calendar import LONDON, bank_holidays, day_label
from .eligibility import Evaluator, load_rules
from .log import log
from .model import (BikeClass, Candidate, CycleLeg, Decision, Eligibility, Provenance, StationStep, Stop, TransitLeg,
                    worst)

PREFERENCES = ("balanced", "least_cycling", "fastest", "fewest_changes")


@dataclass
class SearchParams:
    preference: str = "balanced"
    max_total_cycle_min: float | None = None  # hide options with more cycling than this
    max_access_min: float = 20.0       # cycling to/from a station
    station_radius_m: int = 5500        # crow-fly prefilter before exact cycle routing
    max_pairs: int = 18                 # timetable calls per search (latency/cost bound)
    max_changes: int = 1
    entry_min: float = 3.0              # bike from street to platform (unsurveyed default)
    exit_min: float = 2.0
    change_penalty_min: float = 4.0
    cycle_weight: float = 0.5           # balanced: extra cost per cycling minute
    not_guaranteed_penalty_min: float = 2.0
    rail_kmh_lower_bound: float = 45.0
    cycle_time_factor: float = 1.0      # rider pace vs GraphHopper (1.2 = 20% slower)
    live_window_min: float = 180        # within this of now, attach live line status
    local_timetable: bool = True        # National Rail, Overground, Elizabeth line from the local timetable
    window_min: float = 70              # local search: departures within this of the earliest boarding
    workers: int = 6


@dataclass
class SearchResult:
    origin: tuple[float, float]
    destination: tuple[float, float]
    depart_at: datetime
    bike: BikeClass
    baseline: Candidate | None
    options: list[Candidate]            # ranked by preference (confirmed first)
    blocked: list[Candidate]            # definitely not allowed (or best guess not allowed), with reasons
    later_legal: list[Candidate]
    stats: dict = field(default_factory=dict)
    params: SearchParams = field(default_factory=SearchParams)

    # Back-compat for the spike CLI/report.
    @property
    def hybrids(self) -> list[Candidate]:
        return [c for c in self.options if c.kind == "hybrid"]

    @property
    def rejected(self) -> list[Candidate]:
        return self.blocked

    @property
    def recommendation(self) -> Candidate | None:
        return self.options[0] if self.options else self.baseline


def _crow_km(a, b) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _mins(td: timedelta) -> float:
    return td.total_seconds() / 60


def shown_span(start: datetime, arrive: datetime, ride_only: bool = False) -> tuple[datetime, datetime, int]:
    """The whole-minute leave and arrive times a rider sees, and the minutes between them.

    With a train, leave rounds down and arrive rounds up, so neither promises too
    much. A ride has no timetable to meet, so its total is simply the ride time.
    Either way the total equals the difference between the two times on screen."""
    leave = start.replace(second=0, microsecond=0)
    if ride_only:
        total = round(_mins(arrive - start))
        return leave, leave + timedelta(minutes=total), total
    top = arrive.replace(second=0, microsecond=0)
    up = top if top == arrive else top + timedelta(minutes=1)
    return leave, up, round(_mins(up - leave))


def _fmt(d: datetime) -> str:
    return d.astimezone(LONDON).strftime("%H:%M")


def status_of(c: Candidate) -> str:
    """Rider-facing status: allowed | not_guaranteed | uncertain | unchecked | not_allowed."""
    if c.decision == Decision.ALLOWED:
        return "allowed"
    if c.decision == Decision.ALLOWED_BUT_NOT_GUARANTEED:
        return "not_guaranteed"
    if c.decision == Decision.NOT_ALLOWED:
        return "not_allowed"
    guesses = [e.best_guess for e in c.legs if isinstance(e, Eligibility) and e.decision == Decision.UNKNOWN]
    if guesses and all(g is not None and g.recommendable for g in guesses):
        return "uncertain"  # rules known, a train time had to be estimated
    if any(g == Decision.NOT_ALLOWED for g in guesses):
        return "likely_not_allowed"
    return "unchecked"  # no rule coverage for this operator/line


STATUS_RANK = {"allowed": 0, "not_guaranteed": 0, "uncertain": 1, "unchecked": 2}


@dataclass
class PlanRun:
    """A plan in progress: fills up as station pairs answer."""
    o: tuple
    d: tuple
    t0: datetime
    bike: BikeClass
    base: Candidate | None
    chosen: list
    stats: dict
    options: list = field(default_factory=list)
    blocked: list = field(default_factory=list)
    blocked_pairs: list = field(default_factory=list)
    later: list = field(default_factory=list)
    seen: dict = field(default_factory=dict)  # train key -> the candidate kept for it
    local: dict | None = None  # local timetable search state, for the earliest-legal retry


class Planner:
    def __init__(self, params: SearchParams | None = None):
        self.p = params or SearchParams()
        if self.p.preference not in PREFERENCES:
            raise ValueError(f"preference must be one of {PREFERENCES}")
        self.ev = Evaluator(load_rules(), coords=tfl.coords)

    # ---------------------------------------------------------------- pieces
    def baseline(self, o, d, t0) -> Candidate | None:
        leg = gh.cycle(o, d, "Start", "Destination")
        if not leg:
            return None
        leg.duration_s *= self.p.cycle_time_factor
        mins = leg.duration_s / 60
        c = Candidate("cycle_only", t0, t0 + timedelta(seconds=leg.duration_s), [leg], Decision.ALLOWED,
                      [f"Cycle all the way: {leg.distance_m/1000:.1f} km, {mins:.0f} min."], mins, {"cycle": mins})
        c.cycle_min, c.cycle_km, c.changes, c.confidence, c.warnings = mins, leg.distance_m / 1000, 0, "routed", []
        return c

    def _end_stations(self, point, reverse: bool, bike: BikeClass):
        found = tfl.stations_near(point[0], point[1], self.p.station_radius_m)
        cands = [f for f in found if any(self.ev.may_permit(m, l, bike, f["stop"].id) for m in f["modes"] for l in f["lines"])]
        legs = gh.cycle_many(point, [((f["stop"].lat, f["stop"].lon), f["stop"].name) for f in cands],
                             "Destination" if reverse else "Start", reverse=reverse)
        out = []
        for f, leg in zip(cands, legs):
            if leg:
                leg.duration_s *= self.p.cycle_time_factor
            if leg and leg.duration_s / 60 <= self.p.max_access_min:
                out.append((f, leg))
        return out

    def _journeys(self, board_id: str, alight_id: str, ready: datetime) -> tuple[list[dict] | None, bool]:
        """Concrete departures, or an estimate from a reference day's timetable."""
        js = tfl.rail_journeys(board_id, alight_id, ready, self.p.max_changes)
        if js is not None:
            return js, False
        ref_day = self._reference_day(ready.astimezone(LONDON).date())
        if ref_day is None:
            return None, False
        shift = datetime.combine(ready.astimezone(LONDON).date(), datetime.min.time()) - \
            datetime.combine(ref_day, datetime.min.time())
        js = tfl.rail_journeys(board_id, alight_id, ready - shift, self.p.max_changes)
        if js is None:
            return None, False
        for j in js:
            j["depart"] += shift
            j["arrive"] += shift
            for l in j["legs"]:
                if isinstance(l, TransitLeg):
                    l.depart += shift
                    l.arrive += shift
                    l.estimated = True
                    l.provenance.detail["estimated_from"] = ref_day.isoformat()
        return js, True

    @staticmethod
    def _reference_day(target: date) -> date | None:
        """A day within the planner's horizon with the same service pattern:
        same weekday (Sunday for public holidays), in the coming week."""
        today = datetime.now(LONDON).date()
        hols, _ = bank_holidays()
        want = 6 if target in hols else target.weekday()
        for k in range(1, 8):
            d = today + timedelta(days=k)
            if d.weekday() == want and d not in hols and d != target:
                return d
        return None

    def _build(self, t0, access: CycleLeg, j: dict, egress: CycleLeg, bike: BikeClass, estimated: bool) -> Candidate | None:
        transit = [l for l in j["legs"] if isinstance(l, TransitLeg)]
        first, last = transit[0], transit[-1]
        ready = t0 + timedelta(seconds=access.duration_s, minutes=self.p.entry_min)
        if first.depart < ready:
            return None
        legs: list = [access, StationStep(first.board, "enter", self.p.entry_min, "bike from street to platform"),
                      StationStep(first.board, "wait", _mins(first.depart - ready), "platform wait")]
        decisions, notes, reasons, warnings = [], [], [], []
        in_vehicle, changes = 0.0, 0
        for i, leg in enumerate(transit):
            el = self.ev.evaluate(leg, bike)
            decisions.append(el.decision)
            in_vehicle += _mins(leg.arrive - leg.depart)
            notes.append(f"{leg.line_name} {leg.board.name} {_fmt(leg.depart)} -> {leg.alight.name} {_fmt(leg.arrive)}: "
                         f"{el.decision.value} - {el.summary}")
            if el.decision == Decision.NOT_ALLOWED:
                reasons.append(f"{leg.line_name} {_fmt(leg.depart)}: {el.summary}")
            elif el.decision == Decision.UNKNOWN:
                if el.best_guess is not None:
                    word = "probably allowed" if el.best_guess.recommendable else "probably not allowed"
                    warnings.append(f"{leg.line_name}: {word} - {el.best_guess_reason} (train timing estimated)")
                    if not el.best_guess.recommendable:
                        reasons.append(f"{leg.line_name} {_fmt(leg.depart)}: probably not allowed - {el.best_guess_reason}")
                else:
                    warnings.append(f"{leg.line_name}: bike rules not checked by Cutline - {el.summary}")
            if leg.disrupted:
                warnings.append(f"{leg.line_name}: TfL reports disruption on this leg")
            legs.append(leg)
            legs.append(el)
            if i + 1 < len(transit):
                changes += 1
                ic = self.ev.evaluate_interchange(leg, transit[i + 1], bike)
                if ic:
                    decisions.append(ic.decision)
                    reasons.append(f"Change at {leg.alight.name}: {ic.summary}")
                    legs.append(ic)
                legs.append(StationStep(leg.alight, "interchange", _mins(transit[i + 1].depart - leg.arrive), "change trains with bike"))
        if estimated:
            warnings.insert(0, "Train times estimated from a typical timetable for this day; check nearer the time.")
        legs.append(StationStep(last.alight, "exit", self.p.exit_min, "platform to street"))
        legs.append(egress)
        arrive = last.arrive + timedelta(minutes=self.p.exit_min, seconds=egress.duration_s)
        cycle_min = (access.duration_s + egress.duration_s) / 60
        wait_min = _mins(first.depart - ready)
        breakdown = {"cycle": cycle_min, "station": self.p.entry_min + self.p.exit_min, "wait": wait_min,
                     "in_vehicle": in_vehicle, "interchange": _mins(last.arrive - first.depart) - in_vehicle}
        c = Candidate("hybrid", t0, arrive, legs, worst(decisions), notes, 0.0, breakdown, reasons,
                      first.depart - timedelta(minutes=self.p.entry_min, seconds=access.duration_s))
        c.cycle_min, c.cycle_km = cycle_min, (access.distance_m + egress.distance_m) / 1000
        c.changes, c.confidence, c.warnings = changes, ("estimated" if estimated else "scheduled"), warnings
        return c

    # --------------------------------------------------------------- ranking
    def _score(self, c: Candidate) -> tuple:
        """Sort key by rider preference. Door-to-door minutes are measured from
        the latest sensible leave time, so waiting at home is not penalised."""
        start = c.leave_by if (c.kind == "hybrid" and c.leave_by) else c.depart
        dur = _mins(c.arrive - start)
        nbg = self.p.not_guaranteed_penalty_min if c.decision == Decision.ALLOWED_BUT_NOT_GUARANTEED else 0
        status = STATUS_RANK.get(status_of(c), 3)
        pref = self.p.preference
        if pref == "fastest":
            # Compare what the rider sees: same arrival minute, shorter journey first.
            _, shown_arrive, shown_total = shown_span(start, c.arrive, c.kind == "cycle_only")
            key = (shown_arrive, shown_total)
        elif pref == "least_cycling":
            # Cycling dominates; a little door-to-door time and each change break near-ties
            # (saving 1 min of riding is not worth 13 min more and an extra change).
            key = (c.cycle_min + 0.15 * dur + 2.0 * c.changes,)
        elif pref == "fewest_changes":
            key = (c.changes, c.cycle_min + 0.25 * dur)
        else:
            key = (dur + self.p.cycle_weight * c.cycle_min + self.p.change_penalty_min * c.changes + nbg,)
        c.generalized_cost_min = dur + self.p.cycle_weight * c.cycle_min + self.p.change_penalty_min * c.changes + nbg
        return (status, *key)

    @staticmethod
    def _signature(c: Candidate) -> tuple:
        return tuple((l.line_id, l.board.id, l.alight.id) for l in c.legs if isinstance(l, TransitLeg)) or ("cycle",)

    @staticmethod
    def _trains(c: Candidate) -> tuple | None:
        """The trains ridden, when the source names them (local timetable)."""
        ls = [l for l in c.legs if isinstance(l, TransitLeg)]
        keys = [l.service_ref or l.provenance.detail.get("trip_key") for l in ls]
        if not ls or None in keys:
            return None
        return tuple((k, l.depart.date()) for k, l in zip(keys, ls))

    def _group(self, cands: list[Candidate]) -> list[Candidate]:
        """One card per route; other departures become ``alternatives``. Boarding or
        leaving the same train at a neighbouring station is the same option: only
        the better one (by the rider's preference) is kept."""
        best_by_train: dict[tuple, Candidate] = {}
        rest = []
        for c in cands:
            k = self._trains(c)
            if k is None:
                rest.append(c)
            elif k not in best_by_train or self._score(c) < self._score(best_by_train[k]):
                best_by_train[k] = c
        cands = rest + list(best_by_train.values())
        groups: dict[tuple, list[Candidate]] = {}
        for c in cands:
            groups.setdefault(self._signature(c), []).append(c)
        out = []
        for g in groups.values():
            g.sort(key=self._score)
            best = g[0]
            best.alternatives = sorted({_fmt(next(l for l in x.legs if isinstance(l, TransitLeg)).depart)
                                        for x in g[1:]})[:4]
            out.append(best)
        return out

    # ------------------------------------------------------------------ main
    def prepare(self, o, d, t0: datetime, bike: BikeClass = BikeClass.CONVENTIONAL) -> "PlanRun":
        """Everything that's fast: the cycle-only option and the station pairs to try."""
        stats: dict = {"timetable_calls": 0, "estimated_pairs": 0}
        base = self.baseline(o, d, t0)
        base_min = base.duration_min if base else 120

        origins = self._end_stations(o, reverse=False, bike=bike)
        dests = self._end_stations(d, reverse=True, bike=bike)
        stats["origin_stations"] = [(f["stop"].name, round(l.duration_s / 60, 1)) for f, l in origins]
        stats["destination_stations"] = [(f["stop"].name, round(l.duration_s / 60, 1)) for f, l in dests]

        run = PlanRun(o, d, t0, bike, base, [], stats)
        self._ingest_local(run, origins, dests)
        local = self.p.local_timetable and timetable.day(t0.astimezone(LONDON).date()) is not None

        pairs = []
        for fo, lo in origins:
            for fd, ld in dests:
                if fo["stop"].id == fd["stop"].id:
                    continue
                if local and timetable.covers(fo["stop"].id) and timetable.covers(fd["stop"].id):
                    continue  # answered from the local timetable
                cyc = (lo.duration_s + ld.duration_s) / 60
                rail_lb = _crow_km((fo["stop"].lat, fo["stop"].lon), (fd["stop"].lat, fd["stop"].lon)) / self.p.rail_kmh_lower_bound * 60
                lb = cyc + self.p.entry_min + rail_lb + self.p.exit_min
                if cyc < base_min - 3 and lb < base_min * 1.6 + 15:
                    pairs.append((lb, cyc, fo, lo, fd, ld))
        stats["pairs_considered"] = len(origins) * len(dests)
        stats["pairs_after_bounds"] = len(pairs)
        # A third of the budget each: one train all the way (both stations on a line
        # that may take the bike there), quickest in principle, least cycling. Without
        # the first, near stations with no useful line (or three records of one
        # station) can use up the budget before the obvious direct train is asked about.
        def rides(f, line):
            return any(self.ev.may_permit(m, line, bike, f["stop"].id) for m in f["modes"])
        direct = [p for p in pairs if any(rides(p[2], l) and rides(p[4], l) for l in set(p[2]["lines"]) & set(p[4]["lines"]))]
        share = self.p.max_pairs // 3
        chosen, seen_ids = [], set()
        for ranked in (sorted(direct, key=lambda x: x[0]), sorted(pairs, key=lambda x: x[0]),
                       sorted(pairs, key=lambda x: (x[1], x[0]))):
            n = 0
            for p in ranked:
                k = (p[2]["stop"].id, p[4]["stop"].id)
                if k in seen_ids:
                    continue
                if n >= share:
                    break
                seen_ids.add(k)
                chosen.append(p)
                n += 1
        stats["pairs_queried"] = [(fo["stop"].name, fd["stop"].name, round(lb, 1), round(cyc, 1)) for lb, cyc, fo, _, fd, _ in chosen]
        stats["timetable_calls"] = len(chosen)
        run.chosen = chosen
        return run

    def fetch_pair(self, run: "PlanRun", pair: tuple) -> tuple:
        lb, cyc, fo, lo, fd, ld = pair
        ready = run.t0 + timedelta(seconds=lo.duration_s, minutes=self.p.entry_min)
        try:
            return self._journeys(fo["stop"].id, fd["stop"].id, ready)
        except Exception as e:  # noqa: BLE001  one bad pair must not sink the plan
            log.warning("pair failed %s -> %s: %s", fo["stop"].name, fd["stop"].name, e)
            return None, False

    def _ingest_journey(self, run: "PlanRun", lo: CycleLeg, j: dict, ld: CycleLeg, estimated: bool) -> str | None:
        c = self._build(run.t0, lo, j, ld, run.bike, estimated)
        if not c:
            return None
        key = tuple((l.line_id, l.board.id, l.alight.id, l.depart) for l in c.legs if isinstance(l, TransitLeg))
        # Duplicate station records (rail and Tube Kew Gardens), or the same train from the
        # local timetable and TfL, can reach one train twice. Keep the better one, so the
        # answer never depends on which source answered first.
        kept = run.seen.get(key)
        if kept is not None:
            if (c.arrive, c.cycle_min) >= (kept.arrive, kept.cycle_min):
                return None
            run.options[:] = [x for x in run.options if x is not kept]
            run.blocked[:] = [x for x in run.blocked if x is not kept]
        run.seen[key] = c
        st = status_of(c)
        (run.blocked if st in ("not_allowed", "likely_not_allowed") else run.options).append(c)
        return st

    def ingest(self, run: "PlanRun", pair: tuple, journeys: list | None, estimated: bool) -> None:
        lb, cyc, fo, lo, fd, ld = pair
        if journeys is None:
            run.stats.setdefault("timetable_errors", []).append(f"{fo['stop'].name} -> {fd['stop'].name}")
            return
        run.stats["estimated_pairs"] += int(estimated)
        pair_ok = False
        for j in journeys:
            st = self._ingest_journey(run, lo, j, ld, estimated)
            pair_ok = pair_ok or st in ("allowed", "not_guaranteed")
        if not pair_ok:
            run.blocked_pairs.append((lb, cyc, fo, lo, fd, ld, estimated))

    def station_journeys(self, board_id: str, alight_id: str, ready: datetime) -> tuple[list[dict] | None, bool]:
        """Trains from one station to another: the local timetable when it covers both
        stations, otherwise TfL. Every train is listed; the rules are applied per leg."""
        dy = timetable.day(ready.astimezone(LONDON).date()) if self.p.local_timetable else None
        if dy is None or not (timetable.covers(board_id) and timetable.covers(alight_id)):
            return self._journeys(board_id, alight_id, ready)
        midnight = datetime.combine(dy.date, dtime(0), LONDON)
        found = timetable.find_journeys(dy, {board_id: _wall_min(ready, dy.date)}, {alight_id}, lambda t, s: True,
                                        max_changes=self.p.max_changes, window_min=self.p.window_min,
                                        neighbours=_neighbours)
        stops, meta = _stops(), timetable.info() or {}
        out = []
        for hops in found:
            legs = [_local_leg(dy, h, midnight, stops, meta) for h in hops]
            out.append({"depart": legs[0].depart, "arrive": legs[-1].arrive, "legs": legs, "meta": {}})
        return sorted(out, key=lambda j: (j["depart"], j["arrive"]))[:8], dy.estimated_from is not None

    # ------------------------------------------------------- local timetable
    def _local_search(self, run: "PlanRun", origins: list, dests: list, not_before: datetime | None = None) -> list:
        """Journeys between every nearby rail station pair from the local timetable.
        Returns (access leg, journey, egress leg, estimated) tuples; empty when the
        timetable is not available."""
        dy = timetable.day(run.t0.astimezone(LONDON).date()) if self.p.local_timetable else None
        if dy is None:
            return []
        midnight = datetime.combine(dy.date, dtime(0), LONDON)
        stops = _stops()
        ready, o_leg = {}, {}
        for f, l in origins:
            sid = f["stop"].id
            if not timetable.covers(sid):
                continue
            t = run.t0 + timedelta(seconds=l.duration_s, minutes=self.p.entry_min)
            if not_before and t < not_before:
                t = not_before
            r = _wall_min(t, dy.date)
            if sid not in ready or r < ready[sid]:
                ready[sid], o_leg[sid] = r, l
        d_leg = {f["stop"].id: l for f, l in dests if timetable.covers(f["stop"].id)}
        if not ready or not d_leg:
            return []
        perm: dict = {}

        def boardable(t, sid):
            k = (t.line, sid)
            if k not in perm:
                perm[k] = self.ev.may_permit(t.mode, t.line, run.bike, sid)
            return perm[k]

        found = timetable.find_journeys(dy, ready, set(d_leg), boardable, max_changes=self.p.max_changes,
                                        window_min=self.p.window_min, neighbours=_neighbours)
        meta = timetable.info() or {}
        out = []
        for hops in found:
            legs = [_local_leg(dy, h, midnight, stops, meta) for h in hops]
            j = {"depart": legs[0].depart, "arrive": legs[-1].arrive, "legs": legs, "meta": {}}
            out.append((o_leg[legs[0].board.id], j, d_leg[legs[-1].alight.id], dy.estimated_from is not None))
        return out

    def _ingest_local(self, run: "PlanRun", origins: list, dests: list) -> None:
        t = _time.monotonic()
        found = self._local_search(run, origins, dests)
        base_min = run.base.duration_min if run.base else 120
        for lo, j, ld, est in found:
            cyc = (lo.duration_s + ld.duration_s) / 60
            door = cyc + self.p.entry_min + _mins(j["arrive"] - j["depart"]) + self.p.exit_min
            # The same bounds as station pairs: less cycling than riding all the way, and
            # not absurdly longer (a loop round London to dodge a peak ban).
            if cyc < base_min - 3 and door < base_min * 1.6 + 15:
                self._ingest_journey(run, lo, j, ld, est)
        run.local = {"origins": origins, "dests": dests} if found else None
        run.stats["local_journeys"] = len(found)
        run.stats["local_s"] = round(_time.monotonic() - t, 2)
        if found and found[0][3]:
            run.stats["estimated_pairs"] += 1

    def finish(self, run: "PlanRun") -> None:
        """After all pairs: find the earliest legal option if a window blocked everything."""
        later = []
        confirmed = [c for c in run.options if status_of(c) in ("allowed", "not_guaranteed")]
        if not confirmed and run.blocked and run.local:
            ends = sorted({e for c in run.blocked if (e := self._window_end(c)) and e > run.t0})
            for end in ends[:2]:
                for lo, j, ld, est in self._local_search(run, run.local["origins"], run.local["dests"], not_before=end):
                    t0 = max(run.t0, j["legs"][0].depart - timedelta(seconds=lo.duration_s, minutes=self.p.entry_min))
                    c = self._build(t0, lo, j, ld, run.bike, est)
                    if c and status_of(c) in ("allowed", "not_guaranteed"):
                        later.append(c)
                if later:
                    break
        if not confirmed and run.blocked and not later:
            for lb, cyc, fo, lo, fd, ld, est in sorted(run.blocked_pairs, key=lambda x: x[0])[:2]:
                retry = self._next_window_end(run.blocked, fo["stop"].id)
                if not retry:
                    continue
                run.stats["timetable_calls"] += 1
                js, est2 = self._journeys(fo["stop"].id, fd["stop"].id, retry)
                for j in js or []:
                    c = self._build(retry - timedelta(seconds=lo.duration_s, minutes=self.p.entry_min), lo, j, ld, run.bike, est2)
                    if c and status_of(c) in ("allowed", "not_guaranteed"):
                        later.append(c)
                        break
        run.later = sorted(later, key=lambda c: c.arrive)[:1]
        self._apply_planned(run)

    # ------------------------------------------------------- layer 2: planned changes
    def _apply_planned(self, run: "PlanRun") -> None:
        """TfL's announced closures for the travel date, for legs planned from a typical
        timetable (Tube, DLR) or from TfL. National Rail, Overground and Elizabeth line
        planned works are already in the day's timetable, so for those it only warns.
        A leg inside a closed section is dropped; anything less is a warning."""
        if abs(_mins(run.t0 - datetime.now(LONDON))) <= self.p.live_window_min:
            return  # near-term plans get today's live status instead
        legs = [l for c in run.options for l in c.legs if isinstance(l, TransitLeg)]
        if not legs:
            return
        try:
            st = tfl.planned_status([l.line_id for l in legs], run.t0, run.t0 + timedelta(hours=3))
        except Exception as e:  # noqa: BLE001  an overlay; never fail the plan for it
            run.stats["planned_error"] = str(e)
            return
        run.stats["planned_checked"] = True
        if not st:
            return
        keep = []
        for c in run.options:
            closed = None
            for l in (x for x in c.legs if isinstance(x, TransitLeg)):
                for s_ in st.get(l.line_id, []):
                    from_timetable = l.provenance.source == "nr-schedule"
                    if not from_timetable and _closes(s_, l):
                        closed = f"{l.line_name}: {s_['status']} - {s_['reason'] or ''}".strip(" -")
                    else:
                        msg = f"{l.line_name} {s_['status'].lower()} that day" + (f": {s_['reason']}" if s_.get("reason") else "")
                        if msg not in c.warnings:
                            c.warnings.append(msg)
            if closed:
                c.rejected_reasons.append(closed)
                c.decision = Decision.NOT_ALLOWED  # no train runs: shown under not possible with the reason
                run.blocked.append(c)
            else:
                keep.append(c)
        run.options[:] = keep

    def snapshot(self, run: "PlanRun", final: bool = False) -> SearchResult:
        """The best view of the plan so far. Safe to call repeatedly."""
        stats = run.stats
        options = list(run.options)
        if run.base:
            options.append(run.base)
        cap = self.p.max_total_cycle_min
        if cap is not None:
            stats["hidden_by_cycle_cap"] = sum(1 for c in options if c.cycle_min > cap)
            options = [c for c in options if c.cycle_min <= cap]
        options = sorted(self._group(options), key=self._score)
        blocked = sorted(self._group(list(run.blocked)), key=lambda c: c.arrive)
        for c in options + run.later:
            self._score(c)
        if final:
            self._attach_live(options, run.t0, stats)
            gone = self._attach_live_trains(options[:3], stats)
            if gone:  # a cancelled train is not a choice: show it under not possible with the reason
                for c in gone:
                    c.decision = Decision.NOT_ALLOWED
                options = [c for c in options if all(c is not g for g in gone)]
                blocked = gone + blocked
                stats["live_cancelled"] = len(gone)
        stats["day_type"] = day_label(run.t0)
        stats["cycle_time_factor"] = self.p.cycle_time_factor
        stats["preference"] = self.p.preference
        return SearchResult(run.o, run.d, run.t0, run.bike, run.base, options[:8], blocked[:5], run.later, stats, self.p)

    def plan(self, o, d, t0: datetime, bike: BikeClass = BikeClass.CONVENTIONAL) -> SearchResult:
        t_start = _time.monotonic()
        run = self.prepare(o, d, t0, bike)
        with ThreadPoolExecutor(max_workers=self.p.workers) as ex:
            fetched = list(ex.map(lambda p: (p, self.fetch_pair(run, p)), run.chosen))
        for pair, (journeys, estimated) in fetched:
            self.ingest(run, pair, journeys, estimated)
        self.finish(run)
        result = self.snapshot(run, final=True)
        result.stats["elapsed_s"] = round(_time.monotonic() - t_start, 2)
        return result

    def _attach_live(self, options: list[Candidate], t0: datetime, stats: dict) -> None:
        now = datetime.now(LONDON)
        if abs(_mins(t0 - now)) > self.p.live_window_min:
            stats["live"] = False
            return
        lines = [l.line_id for c in options for l in c.legs if isinstance(l, TransitLeg)]
        try:
            st = tfl.line_status(lines)
        except Exception as e:  # live data is an overlay; never fail the plan for it
            stats["live_error"] = str(e)
            return
        stats["live"] = True
        for c in options:
            for l in c.legs:
                if isinstance(l, TransitLeg) and (s := st.get(l.line_id)) and s["severity"] != 10:
                    msg = f"{l.line_name}: {s['status']} now" + (f" - {s['reason']}" if s.get("reason") else "")
                    generic = f"{l.line_name}: TfL reports disruption on this leg"
                    c.warnings = [w for w in c.warnings if w != generic]
                    if msg not in c.warnings:
                        c.warnings.append(msg)

    def _window_end(self, c: Candidate) -> datetime | None:
        legs = [l for l in c.legs if isinstance(l, TransitLeg)]
        return self._next_window_end([c], legs[0].board.id) if legs else None

    # ------------------------------------------------------- layer 3: live trains
    def _attach_live_trains(self, options: list[Candidate], stats: dict, horizon_min: float = 60) -> list[Candidate]:
        """For the top options leaving soon, match each train to its live running.
        National Rail, Overground and Elizabeth line trains use National Rail's live
        departure board (Darwin); the Tube and DLR use TfL's arrivals. Adds the expected
        time and platform, warns about delays and changes the delay makes too tight, and
        returns the options whose train is cancelled."""
        now = datetime.now(LONDON)
        cancelled: list[Candidate] = []
        for c in options:
            trains = [l for l in c.legs if isinstance(l, TransitLeg)]
            if not trains or not (0 <= _mins(trains[0].depart - now) <= horizon_min):
                continue
            matched = 0
            for i, l in enumerate(trains):
                if _mins(l.depart - now) > horizon_min:
                    continue
                live = _live_for(l, now, stats)
                if live is None:
                    continue
                if live.get("missing"):
                    msg = (f"{l.line_name} {_fmt(l.depart)} is missing from {live['source']} live times at "
                           f"{_short_name(l.board.name)}; it may not run")
                    if msg not in c.warnings:
                        c.warnings.append(msg)
                    continue
                if live.get("cancelled"):
                    why = live.get("reason") or ""
                    c.rejected_reasons.append(f"{l.line_name} {_fmt(l.depart)}: cancelled" + (f". {why}" if why else ""))
                    cancelled.append(c)
                    break
                l.live = live
                matched += 1
                late = live.get("late_min")
                reason = f": {live['reason']}" if live.get("reason") else ""
                if late is None:
                    msg = f"{l.line_name} {_fmt(l.depart)} is delayed, no estimate yet (live){reason}"
                elif late >= 3:
                    msg = f"{l.line_name} {_fmt(l.depart)} running about {late} min late (live){reason}"
                else:
                    msg = None
                if msg and msg not in c.warnings:
                    c.warnings.append(msg)
                if late is not None and i + 1 < len(trains) and \
                        _mins(trains[i + 1].depart - (l.arrive + timedelta(minutes=max(late, 0)))) < 4:
                    msg = f"Change at {_short_name(l.alight.name)} is tight with the live delay"
                    if msg not in c.warnings:
                        c.warnings.append(msg)
            if matched and c not in cancelled:
                c.confidence = "live"
                stats["live_trains"] = stats.get("live_trains", 0) + matched
        return cancelled

    def _next_window_end(self, rejected: list[Candidate], board_id: str) -> datetime | None:
        rules = {r["id"]: r for r in load_rules()["rules"]}
        for c in rejected:
            legs = [l for l in c.legs if isinstance(l, TransitLeg)]
            if not legs or legs[0].board.id != board_id:
                continue
            for el in (x for x in c.legs if isinstance(x, Eligibility)):
                for t in el.trace:
                    r = rules.get(t.rule_id)
                    if t.result == "applies" and r and r.get("kind") == "restrict" and "window" in r:
                        h, m = map(int, r["window"]["to"].split(":"))
                        return legs[0].depart.astimezone(LONDON).replace(hour=h, minute=m, second=0)
        return None


def compare_with_tfl(o, d, t0, bike: BikeClass = BikeClass.CONVENTIONAL) -> dict:
    """TfL planner with bike carried, re-checked by Cutline's rule engine."""
    ev = Evaluator(load_rules(), coords=tfl.coords)
    t_start = _time.monotonic()
    journeys, meta = tfl.tfl_bike_journeys(o, d, t0)
    rows = []
    for j in journeys:
        transit = [l for l in j["legs"] if isinstance(l, TransitLeg)]
        evals = [ev.evaluate(l, bike) for l in transit]
        ics = [ic for a, b in zip(transit, transit[1:]) if (ic := ev.evaluate_interchange(a, b, bike))]
        decision = worst([e.decision for e in evals] + [i.decision for i in ics]) if transit else Decision.ALLOWED
        rows.append({
            "depart": j["depart"], "arrive": j["arrive"], "duration_min": j["duration_min"],
            "summary": " + ".join(
                (f"{l.line_name} {l.board.name}->{l.alight.name} {_fmt(l.depart)}" if isinstance(l, TransitLeg)
                 else f"{l['mode']} {l['minutes']}m") for l in j["legs"]),
            "cutline_decision": decision.value,
            "cutline_reasons": [e.summary for e in evals if not e.decision.recommendable] + [i.summary for i in ics],
        })
    return {"journeys": rows, "source": meta, "elapsed_s": round(_time.monotonic() - t_start, 2)}


def timetable_info() -> dict:
    """Which timetable sources plans use, for reports and the benchmark."""
    i = timetable.info()
    if not i:
        return {"summary": "TfL Journey Planner, one call per station pair (no local timetable)"}
    return {"summary": i["summary"] + "; Tube and DLR from TfL Journey Planner per station pair",
            "national_rail": {k: i[k] for k in ("source_file", "sequence", "extract_timestamp", "built_at", "covers")}}


# ---------------------------------------------------------- overlays
def _closes(status: dict, leg: TransitLeg) -> bool:
    """Whether an announced status closes this leg: a whole-line closure or suspension,
    or a part closure "between A and B" that the leg rides through or ends inside."""
    import re
    sev = status.get("severity")
    if sev in (1, 2, 4):  # closed, suspended, planned closure
        return True
    if sev not in (3, 5):  # part suspended, part closure
        return False
    names = [_norm_station(s.name) for s in leg.stops]
    for a, b in re.findall(r"between ([A-Z][\w .&'()-]+?) and ([A-Z][\w .&'()-]+?)(?:[.,;]| stations| -|$)",
                           status.get("reason") or ""):
        a, b = _norm_station(a), _norm_station(b)
        ia = next((i for i, n in enumerate(names) if n == a), None)
        ib = next((i for i, n in enumerate(names) if n == b), None)
        if ia is not None and ib is not None:
            return True  # the leg runs through the closed section
        one = ia if ia is not None else ib
        if one is not None and 0 < one < len(names) - 1:
            return True  # the leg passes a closure boundary, so part of it is closed
    return False


def _norm_station(name: str) -> str:
    import re
    n = name.lower().replace("&", "and").replace("st.", "st")
    n = re.sub(r"\b(rail|underground|dlr|station|london)\b", " ", n)
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


TFL_LIVE_MODES = {"tube", "dlr", "overground", "elizabeth-line"}


def _live_for(l: TransitLeg, now: datetime, stats: dict) -> dict | None:
    """The train's live running, or None when no live source covers it.
    ``{"missing": True}`` means the feed lists other trains of this operator but not this one."""
    if l.mode not in ("tube", "dlr") and darwin.available():
        crs_b, crs_a = timetable.crs_of(l.board.id), timetable.crs_of(l.alight.id)
        if crs_b and crs_a:
            try:
                svcs, meta = darwin.departures(crs_b, to_crs=crs_a, offset_min=int(_mins(l.depart - now)) - 5,
                                               window_min=20)
            except Exception as e:  # noqa: BLE001  live data is an overlay; fall back to TfL
                stats["live_darwin_error"] = str(e)
            else:
                stats["live_darwin_calls"] = stats.get("live_darwin_calls", 0) + 1
                return _darwin_live(l, svcs, meta)
    if l.mode not in TFL_LIVE_MODES:
        return None
    try:
        preds, meta = tfl.arrivals(l.board.id)
    except Exception as e:  # noqa: BLE001
        stats["live_trains_error"] = str(e)
        return None
    p = _match_prediction(l, preds)
    if p is None:
        # TfL's feed is often thin for the Overground: only a skipped train means something.
        return {"missing": True, "source": "TfL's"} if _skipped_by_feed(l, preds) else None
    expected = datetime.fromisoformat(p["expectedArrival"].replace("Z", "+00:00")).astimezone(LONDON)
    return {"expected": expected.isoformat(timespec="minutes"), "late_min": round(_mins(expected - l.depart)),
            "platform": p.get("platformName"), "destination": p.get("destinationName"),
            "source": "TfL arrivals", "retrieved_at": meta.get("retrieved_at")}


def _darwin_live(l: TransitLeg, svcs: list[dict], meta: dict) -> dict | None:
    """Match the train on National Rail's board (already filtered to trains calling at the
    alighting station) by its scheduled departure, which both come from the same timetable."""
    import re
    sched = _fmt(l.depart)
    s = next((x for x in svcs if x.get("std") == sched), None)
    if s is None:
        op = (l.provenance.detail or {}).get("operator") if l.provenance else None
        same_op = bool(op) and any(x.get("operatorCode") == op for x in svcs)
        return {"missing": True, "source": "National Rail's"} if same_op else None
    base = {"platform": s.get("platform"), "service_id": s.get("serviceID"),
            "destination": ", ".join(d.get("locationName", "") for d in s.get("destination") or []),
            "source": "National Rail (Darwin)", "retrieved_at": meta.get("retrieved_at")}
    etd = (s.get("etd") or "").strip()
    if s.get("isCancelled") or etd == "Cancelled":
        return base | {"cancelled": True, "reason": s.get("cancelReason")}
    if s.get("filterLocationCancelled"):
        return base | {"cancelled": True, "reason": f"It will not stop at {_short_name(l.alight.name)}. "
                                                     + (s.get("cancelReason") or "")}
    if etd == "On time":
        exp = l.depart
    elif re.fullmatch(r"\d\d:\d\d", etd):
        local = l.depart.astimezone(LONDON)
        exp = local.replace(hour=int(etd[:2]), minute=int(etd[3:]), second=0, microsecond=0)
        if _mins(exp - local) < -720:
            exp += timedelta(days=1)
        elif _mins(exp - local) > 720:
            exp -= timedelta(days=1)
    else:  # "Delayed": late, with no estimate yet
        return base | {"expected": None, "late_min": None, "reason": s.get("delayReason")}
    return base | {"expected": exp.astimezone(LONDON).isoformat(timespec="minutes"),
                   "late_min": round(_mins(exp - l.depart)), "reason": s.get("delayReason")}


def _onward(l: TransitLeg) -> set[str] | None:
    if l.calls:
        ids = [c[0] for c in l.calls]
        if l.board.id in ids:
            return set(ids[ids.index(l.board.id) + 1:])
    return None


def _skipped_by_feed(l: TransitLeg, preds: list[dict]) -> bool:
    """True when the feed predicts a later train on this line heading the same way,
    so this train's absence means something (not just a gap in TfL's coverage)."""
    onward = _onward(l)
    for p in preds:
        if p.get("lineId") != l.line_id or (onward is not None and p.get("destinationNaptanId") not in onward):
            continue
        try:
            exp = datetime.fromisoformat(p["expectedArrival"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if 5 < _mins(exp - l.depart) <= 60:
            return True
    return False


def _match_prediction(l: TransitLeg, preds: list[dict]) -> dict | None:
    """The live prediction for this train: same line, heading to a stop the train
    still calls at, expected closest to the timetable (-5 to +20 min)."""
    onward = _onward(l)
    best, best_gap = None, None
    for p in preds:
        if p.get("lineId") != l.line_id:
            continue
        dest = p.get("destinationNaptanId")
        if onward is not None and dest and dest not in onward:
            continue
        if onward is None and dest == l.board.id:
            continue
        try:
            exp = datetime.fromisoformat(p["expectedArrival"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        gap = _mins(exp - l.depart)
        if -5 <= gap <= 20 and (best_gap is None or abs(gap) < abs(best_gap)):
            best, best_gap = p, gap
    return best


# ------------------------------------------------------------- local legs
@functools.lru_cache(maxsize=1)
def _stops() -> dict[str, Stop]:
    return {e["stop"].id: e["stop"] for e in tfl.station_index()}


@functools.lru_cache(maxsize=1)
def _neighbour_index() -> dict[str, list[tuple[str, float]]]:
    """Changes with a bike: 5 min on the same station, or to a separate station record
    within 350 m (Whitechapel Overground, Elizabeth line and Underground), plus walking time."""
    st = list(_stops().values())
    grid: dict[tuple[int, int], list[Stop]] = {}
    for s in st:
        grid.setdefault((int(s.lat * 200), int(s.lon * 120)), []).append(s)
    out: dict[str, list[tuple[str, float]]] = {}
    for s in st:
        gx, gy = int(s.lat * 200), int(s.lon * 120)
        near = [(s.id, 5.0)]
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for n in grid.get((gx + dx, gy + dy), []):
                    if n.id != s.id and (m := _crow_km((s.lat, s.lon), (n.lat, n.lon)) * 1000) <= 350:
                        near.append((n.id, 6.0 + m / 70))
        out[s.id] = near
    return out


def _neighbours(sid: str) -> list[tuple[str, float]]:
    return _neighbour_index().get(sid, [(sid, 5.0)])


def _wall_min(t: datetime, day0: date) -> float:
    """Minutes after ``day0``'s midnight on the London wall clock (as timetables count)."""
    t = t.astimezone(LONDON)
    return (t.date() - day0).days * 1440 + t.hour * 60 + t.minute + t.second / 60


def _at(midnight: datetime, minutes: float) -> datetime:
    return midnight + timedelta(minutes=minutes)  # wall-clock arithmetic in Europe/London


@functools.lru_cache(maxsize=1)
def _line_names() -> dict[str, str]:
    try:
        return tfl.line_names()
    except Exception:  # noqa: BLE001  names are cosmetic
        return {}


def _short_name(name: str) -> str:
    for tail in (" Rail Station", " Underground Station", " DLR Station"):
        name = name.removesuffix(tail)
    return name


def _local_leg(dy, h, midnight: datetime, stops: dict[str, Stop], meta: dict) -> TransitLeg:
    t = dy.trips[h.trip]
    calls = [(sid, _at(midnight, a), _at(midnight, d), c) for sid, a, d, c in zip(t.stops, t.arr, t.dep, t.is_call)]
    ride = [stops[t.stops[k]] for k in range(h.board, h.alight + 1) if t.is_call[k] and t.stops[k] in stops]
    tube = t.uid.startswith("tfl:")
    last_call = next(t.stops[k] for k in range(len(t.stops) - 1, -1, -1) if t.is_call[k])
    if tube:
        source, retrieved = "tfl-timetable", (meta.get("tube") or {}).get("built_at", "")
        detail = {"line": t.line, "schedule": t.valid[1], "typical_timetable": True, "trip_key": t.uid,
                  "board_naptan": ride[0].id, "alight_naptan": ride[-1].id}
    else:
        source, retrieved = "nr-schedule", meta.get("extract_timestamp", "")
        detail = {"train_uid": t.uid, "stp_indicator": t.stp, "headcode": t.headcode, "operator": t.atoc,
                  "schedule_valid": list(t.valid),
                  "cif_sequence": meta.get("sequence"), "extract": meta.get("extract_timestamp"),
                  "platform": t.platform[h.board], "board_naptan": ride[0].id, "alight_naptan": ride[-1].id}
    if dy.estimated_from:
        detail["estimated_from"] = dy.estimated_from.isoformat()
    return TransitLeg(
        mode=t.mode, line_id=t.line, line_name=_line_names().get(t.line, t.line.replace("-", " ").title()),
        direction=_short_name(stops[last_call].name) if last_call in stops else "",
        board=ride[0], alight=ride[-1], stops=ride,
        depart=_at(midnight, t.dep[h.board]), arrive=_at(midnight, t.arr[h.alight]),
        service_ref=None if tube else t.uid, provenance=Provenance(source, retrieved, detail),
        estimated=dy.estimated_from is not None, calls=calls)
