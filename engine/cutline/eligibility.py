"""Rule evaluator: decides whether a bicycle may be carried on a concrete leg.

Design (docs/routing-design.md, "Eligibility"):

* Closed world. A leg needs a matching ``permit`` rule; otherwise UNKNOWN.
* ``ban`` rules beat everything; ``exception`` rules cancel the restrictions
  they name; ``restrict`` rules are evaluated against the *event* they are
  anchored to (time on train, or the train's time at an anchor station).
* Event times the source cannot pin down are represented as intervals. If the
  interval is wholly inside the restriction window the rule applies, if wholly
  outside it does not, otherwise the outcome is INDETERMINATE and the leg is
  withheld as UNKNOWN rather than guessed.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Callable

from .calendar import LONDON, day_label, is_restricted_day
from .model import BikeClass, Decision, Eligibility, RuleOutcome, Stop, TransitLeg

RULES_PATH = Path(__file__).with_name("rules.json")

EST_TRAIN_KMH = 40.0  # assumed average train speed when estimating unseen call times

APPLIES, NO, MAYBE, OUT = "applies", "does_not_apply", "indeterminate", "not_in_scope"

CoordLookup = Callable[[str], tuple[float, float] | None]


@lru_cache(maxsize=1)
def load_rules() -> dict:
    return json.loads(RULES_PATH.read_text())


def _hm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def _dist_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


@dataclass
class Interval:
    lo: datetime
    hi: datetime
    exact: bool  # True when lo/hi are the scheduled event bounds, not an inference

    def describe(self) -> str:
        f = lambda d: d.astimezone(LONDON).strftime("%H:%M")
        if self.lo == self.hi:
            return f"at {f(self.lo)}"
        day_start = self.lo.replace(hour=0, minute=0)
        if self.lo <= day_start:
            return f"at an unknown time before {f(self.hi)}"
        if self.hi >= day_start + timedelta(hours=23, minutes=59):
            return f"at an unknown time after {f(self.lo)}"
        return f"between {f(self.lo)} and {f(self.hi)}"


class Evaluator:
    def __init__(self, rules: dict | None = None, coords: CoordLookup | None = None):
        self.pack = rules or load_rules()
        self.sets = {k: set(v) for k, v in self.pack["sets"].items()}
        self.sources = self.pack["sources"]
        self.coords = coords or (lambda _id: None)

    # ------------------------------------------------------------------ scope
    def _in_scope(self, rule: dict, leg: TransitLeg, bike: BikeClass) -> bool:
        if leg.mode not in rule.get("modes", [leg.mode]):
            return False
        if "lines" in rule and leg.line_id not in rule["lines"]:
            return False
        if bike.value not in rule.get("bike_classes", [bike.value]):
            return False
        sec = rule.get("section")
        if sec and not self._section_match(sec, leg):
            return False
        return True

    def _section_match(self, sec: dict, leg: TransitLeg) -> bool:
        members = self.sets[sec["set"]]
        ids = [s.id for s in leg.stops]
        match = sec["match"]
        if match == "touches":
            return any(i in members for i in ids)
        if match == "all_stops_within":
            return all(i in members for i in ids)
        if match == "traverses":  # two consecutive calls inside the section
            return any(a in members and b in members for a, b in zip(ids, ids[1:]))
        raise ValueError(match)

    # --------------------------------------------------------------- timing
    def _window(self, rule: dict, leg: TransitLeg) -> tuple[datetime, datetime]:
        day = leg.depart.astimezone(LONDON).date()
        w = rule["window"]
        lo = datetime.combine(day, _hm(w["from"]), LONDON)
        hi = datetime.combine(day, _hm(w["to"]), LONDON)
        return lo, hi

    def _event_interval(self, rule: dict, leg: TransitLeg, estimate: bool = False) -> tuple[str, Interval | None, str]:
        """Return (status, interval, note). status OUT means rule not relevant."""
        anchor = rule.get("anchor", {"type": "on_train"})
        day0 = leg.depart.astimezone(LONDON).replace(hour=0, minute=0, second=0, microsecond=0)
        day1 = day0 + timedelta(hours=23, minutes=59, seconds=59)
        ids = [s.id for s in leg.stops]

        if anchor["type"] == "on_train":
            sec = anchor.get("section")
            if not sec:
                return "ok", Interval(leg.depart, leg.arrive, True), "time on train"
            members = self.sets[sec]
            inside = [i for i, sid in enumerate(ids) if sid in members]
            if not any(b - a == 1 for a, b in zip(inside, inside[1:])):
                return OUT, None, "leg does not run through the restricted section"
            exact = ids[0] in members and ids[-1] in members
            return "ok", Interval(leg.depart, leg.arrive, exact), "time on train within section"

        # station_event
        anchors = self.sets[anchor["stations"]]
        branch = anchor.get("branch")
        if branch and not any(i in self.sets[branch] for i in ids):
            return OUT, None, "leg is not on the branch this rule covers"
        event = anchor["event"]  # "arrive" (incl. pass, travelling towards) | "depart" (incl. pass, travelling away)
        pos = [i for i, sid in enumerate(ids) if sid in anchors]
        last = len(ids) - 1
        if pos and estimate and 0 < pos[0] < len(ids) - 1:
            # Interpolate the train's time at an intermediate anchor by distance.
            a = leg.stops[pos[0]]
            d1 = _dist_km((leg.board.lat, leg.board.lon), (a.lat, a.lon))
            d2 = _dist_km((a.lat, a.lon), (leg.alight.lat, leg.alight.lon))
            frac = d1 / (d1 + d2) if d1 + d2 else 0.5
            t = leg.depart + (leg.arrive - leg.depart) * frac
            if event == "arrive" or event == "depart":
                return "ok", Interval(t, t, True), "estimated time at anchor station (interpolated)"
        if leg.calls:
            known = self._from_calls(rule, leg, anchors, event)
            if known is not None:
                return known
        if pos:
            i = pos[0]
            if event == "arrive":
                if i == 0:
                    return OUT, None, "train starts the rider's leg at the anchor (not arriving there)"
                iv = Interval(leg.arrive, leg.arrive, True) if i == last else Interval(leg.depart, leg.arrive, False)
            else:
                if i == last:
                    return OUT, None, "rider's leg ends at the anchor (train is not departing it with the rider)"
                iv = Interval(leg.depart, leg.depart, True) if i == 0 else Interval(leg.depart, leg.arrive, False)
            return "ok", iv, "train's time at anchor station"

        # Anchor outside the rider's leg: infer direction from geography.
        anchor_xy = [xy for a in anchors if (xy := self.coords(a))]
        if not anchor_xy:
            return "unknown_geo", None, "no coordinates for anchor station"
        d = lambda s: min(_dist_km((s.lat, s.lon), xy) for xy in anchor_xy)
        towards = d(leg.alight) < d(leg.board)
        if event == "arrive":
            if not towards:
                return OUT, None, "train is travelling away from the anchor"
            if estimate:
                t = leg.arrive + timedelta(hours=d(leg.alight) / EST_TRAIN_KMH)
                return "ok", Interval(t, t, True), "estimated time the train reaches the anchor"
            return "ok", Interval(leg.arrive, day1, False), "train reaches the anchor after the rider alights"
        if towards:
            return OUT, None, "train is travelling towards the anchor"
        if estimate:
            t = leg.depart - timedelta(hours=d(leg.board) / EST_TRAIN_KMH)
            return "ok", Interval(t, t, True), "estimated time the train left the anchor"
        return "ok", Interval(day0, leg.depart, False), "train left the anchor before the rider boarded"

    def _from_calls(self, rule: dict, leg: TransitLeg, anchors: set, event: str):
        """Exact event time from the train's full run. The rules name trains "timed to
        arrive at or pass through *any* central London station" (or leave one), so every
        anchor call counts: for 'arrive', those after the rider boards (the train is
        heading for them); for 'depart', those before the rider gets off. The rule
        applies when any of them falls in the window. None when the run cannot settle it."""
        ids = [c[0] for c in leg.calls]
        try:
            b = ids.index(leg.board.id)
            a = ids.index(leg.alight.id, b + 1)
        except ValueError:
            return None
        names = {s.id: s.name for s in leg.stops}
        label = lambda c: names.get(c[0], c[0])
        if event == "arrive":
            hits = [(c[1], c) for c in leg.calls[b + 1:] if c[0] in anchors]
            verb, none = "reaches", "the train does not go on to the anchor station"
        else:
            hits = [(c[2], c) for c in leg.calls[:a] if c[0] in anchors]
            verb, none = "leaves", "the train has not called at the anchor station"
        if not hits:
            return OUT, None, none
        w0, w1 = self._window(rule, leg)
        t, c = next(((t, c) for t, c in hits if w0 <= t < w1), hits[0])
        return "ok", Interval(t, t, True), f"train {verb} {label(c)} (timetable)"

    def _test(self, rule: dict, leg: TransitLeg, estimate: bool = False) -> tuple[str, str]:
        if "window" not in rule:  # unconditional within scope (section exceptions)
            return APPLIES, "leg is entirely within the rule's section"
        if not is_restricted_day(leg.depart):
            return NO, f"{day_label(leg.depart)}: weekday windows do not apply"
        status, iv, note = self._event_interval(rule, leg, estimate)
        if status == OUT:
            return OUT, note
        if status == "unknown_geo" or iv is None:
            return MAYBE, note
        w0, w1 = self._window(rule, leg)
        wtxt = f"{rule['window']['from']}-{rule['window']['to']}"
        on_train = rule.get("anchor", {}).get("type", "on_train") == "on_train"
        if on_train and iv.exact:
            hit = iv.lo < w1 and iv.hi >= w0
            return (APPLIES if hit else NO), f"{note} {iv.describe()} {'overlaps' if hit else 'is outside'} {wtxt}"
        if iv.exact and iv.lo == iv.hi:
            hit = w0 <= iv.lo < w1
            return (APPLIES if hit else NO), f"{note} {iv.describe()} {'is inside' if hit else 'is outside'} {wtxt}"
        if iv.hi < w0 or iv.lo >= w1:
            return NO, f"{note} {iv.describe()}, outside {wtxt}"
        if w0 <= iv.lo and iv.hi < w1:
            return APPLIES, f"{note} {iv.describe()}, inside {wtxt}"
        return MAYBE, f"{note} {iv.describe()}: cannot tell whether it falls in {wtxt} without the train's full timetable"

    # -------------------------------------------------------------- public
    def may_permit(self, mode: str, line_id: str, bike: BikeClass, station_id: str | None = None) -> bool:
        """Cheap pre-check used for candidate generation (never for a decision).

        With ``station_id``, section-limited permits only count if the station
        lies inside the section (e.g. Piccadilly is permitted west of Barons
        Court, not at Caledonian Road)."""
        for r in self.pack["rules"]:
            if not (r["kind"] == "permit" and mode in r.get("modes", [mode])
                    and line_id in r.get("lines", [line_id]) and bike.value in r.get("bike_classes", [bike.value])):
                continue
            sec = r.get("section")
            if station_id is None or not sec or station_id in self.sets[sec["set"]]:
                return True
        return False

    def evaluate(self, leg: TransitLeg, bike: BikeClass = BikeClass.CONVENTIONAL) -> Eligibility:
        """Strict evaluation; if the result is UNKNOWN only because an event
        time is missing, attach a best guess computed from estimated times."""
        strict = self._evaluate(leg, bike, estimate=False)
        if strict.decision == Decision.UNKNOWN and any(t.result == MAYBE for t in strict.trace):
            guess = self._evaluate(leg, bike, estimate=True)
            if guess.decision != Decision.UNKNOWN:
                strict.best_guess = guess.decision
                strict.best_guess_reason = guess.summary
        return strict

    def _evaluate(self, leg: TransitLeg, bike: BikeClass, estimate: bool) -> Eligibility:
        trace: list[RuleOutcome] = []
        scoped = [r for r in self.pack["rules"] if self._in_scope(r, leg, bike)]

        def out(rule: dict, result: str, reason: str) -> None:
            src = self.sources.get(rule["source"], {})
            trace.append(RuleOutcome(rule["id"], rule["kind"], result, reason, src.get("url"), src.get("checked")))

        bans = [r for r in scoped if r["kind"] == "ban"]
        for r in bans:
            out(r, APPLIES, r["text"])
        if bans:
            return Eligibility(Decision.NOT_ALLOWED, bans[0]["text"], trace)

        permits = [r for r in scoped if r["kind"] == "permit"]
        if not permits:
            closed = [r for r in scoped if r["kind"] == "closed_list"]
            if closed:  # the source is an exhaustive list: outside it means no
                out(closed[0], APPLIES, closed[0]["text"])
                return Eligibility(Decision.NOT_ALLOWED, closed[0]["text"], trace)
            gaps = [r for r in scoped if r["kind"] == "gap"]
            for r in gaps:
                out(r, APPLIES, r["text"])
            msg = gaps[0]["text"] if gaps else (
                f"No rule in pack {self.pack['version']} covers {leg.line_name} ({leg.mode}) "
                f"for a {bike.value} bike; unknown is never treated as allowed.")
            return Eligibility(Decision.UNKNOWN, msg, trace)
        for r in permits:
            out(r, APPLIES, r["text"])

        exceptions = {}
        for r in (r for r in scoped if r["kind"] == "exception"):
            res, why = self._test(r, leg, estimate)
            out(r, res, why)
            exceptions[r["id"]] = (r, res)

        blocking, uncertain = [], []
        for r in (r for r in scoped if r["kind"] == "restrict"):
            res, why = self._test(r, leg, estimate)
            overriding = [e for e, (er, eres) in exceptions.items() if r["id"] in er.get("overrides", [])]
            if res in (APPLIES, MAYBE) and any(exceptions[e][1] == APPLIES for e in overriding):
                out(r, "overridden", f"{why}; overridden by {', '.join(overriding)}")
                continue
            if res == APPLIES and any(exceptions[e][1] == MAYBE for e in overriding):
                out(r, MAYBE, f"{why}; an exception might apply but cannot be confirmed")
                uncertain.append(r)
                continue
            out(r, res, why)
            if res == APPLIES:
                blocking.append((r, why))
            elif res == MAYBE:
                uncertain.append(r)

        if blocking:
            r, why = blocking[0]
            return Eligibility(Decision.NOT_ALLOWED, f"{r['text']} ({why})", trace)
        if uncertain:
            return Eligibility(Decision.UNKNOWN, f"Cannot confirm: {uncertain[0]['text']}", trace)
        nbg = any(p.get("capacity_not_guaranteed") for p in permits)
        decision = Decision.ALLOWED_BUT_NOT_GUARANTEED if nbg else Decision.ALLOWED
        summary = permits[0]["text"]
        overridden = [t for t in trace if t.result == "overridden"]
        if overridden:
            used = [er["text"] for er, eres in exceptions.values() if eres == APPLIES]
            summary = f"Peak restriction lifted by exception: {used[0]}" if used else summary
        else:
            timed = [t for t in trace if t.effect == "restrict" and t.result == NO]
            if timed:
                wins = sorted({w for t in timed for w in __import__("re").findall(r"\d\d:\d\d-\d\d:\d\d", t.reason)})
                summary += (f" Checked: your train times are outside {' and '.join(wins)}." if wins
                            else f" Checked: {timed[0].reason}.")
        if nbg:
            summary += " Space is at staff discretion."
        return Eligibility(decision, summary, trace)

    def evaluate_interchange(self, prev: TransitLeg, nxt: TransitLeg, bike: BikeClass) -> Eligibility | None:
        """Station/mode changes have their own rules, separate from train legs."""
        for ban in self.pack["interchange_bans"]:
            if (prev.mode == ban["from_mode"] and nxt.mode == ban["to_mode"]
                    and prev.alight.id in ban["stations"] and nxt.line_id in ban["to_lines"]):
                src = self.sources[ban["source"]]
                t = [RuleOutcome(ban["id"], "ban", APPLIES, ban["text"], src["url"], src["checked"])]
                return Eligibility(Decision.NOT_ALLOWED, ban["text"], t)
        return None
