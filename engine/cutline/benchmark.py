"""Routing benchmark: trips riders reported as misses, with the routes they expected.

``benchmarks/trips.json`` names a weekday and time per trip, so a trip never
expires: each run plans the next such day. A trip passes when every expected
route is offered within its rank limit and no forbidden line is offered.
"""

from __future__ import annotations

import json
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from .calendar import LONDON, bank_holidays
from .model import TransitLeg

ROOT = Path(__file__).resolve().parent.parent
TRIPS = ROOT / "benchmarks" / "trips.json"
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def load() -> dict:
    return json.loads(TRIPS.read_text())


def trip_time(trip: dict, base: date | None = None) -> datetime:
    """The next ``weekday`` after ``base`` (default today) that is not a public holiday."""
    base = base or datetime.now(LONDON).date()
    want = WEEKDAYS.index(trip["weekday"])
    hols, _ = bank_holidays()
    d = base + timedelta(days=1)
    while d.weekday() != want or d in hols:
        d += timedelta(days=1)
    h, m = map(int, trip["time"].split(":"))
    return datetime(d.year, d.month, d.day, h, m, tzinfo=LONDON)


def _any(v) -> set:
    return set(v) if isinstance(v, list) else {v}


def _leg_matches(want: dict, leg: TransitLeg) -> bool:
    return all(k not in want or getattr(leg, attr) in _any(want[k])
               for k, attr in (("line", "line_id"), ("board", "board_id"), ("alight", "alight_id")))


class _L:
    """A transit leg reduced to the fields expectations compare."""
    def __init__(self, l: TransitLeg):
        self.line_id, self.board_id, self.alight_id = l.line_id, l.board.id, l.alight.id
        self.depart_hm = l.depart.astimezone(LONDON).strftime("%H:%M")


def _route(c) -> list[_L]:
    return [_L(l) for l in c.legs if isinstance(l, TransitLeg)]


def _route_matches(want: list[dict], c) -> bool:
    got = _route(c)
    return len(got) == len(want) and all(_leg_matches(w, g) for w, g in zip(want, got))


def describe(c) -> str:
    from .search import status_of
    trains = [l for l in c.legs if isinstance(l, TransitLeg)]
    if not trains:
        return f"cycle only, {c.duration_min:.0f} min"
    f = lambda d: d.astimezone(LONDON).strftime("%H:%M")
    legs = "; ".join(f"{l.line_name} {l.board.name} {f(l.depart)} -> {l.alight.name} {f(l.arrive)}" for l in trains)
    return f"{legs} | arrive {f(c.arrive)}, cycle {c.cycle_min:.0f} min, {status_of(c)}, {c.confidence}"


def check(trip: dict, r) -> list[dict]:
    out = []
    for e in trip.get("expect", []):
        rank = next((i + 1 for i, c in enumerate(r.options) if _route_matches(e["route"], c)), None)
        blocked = any(_route_matches(e["route"], c) for c in r.blocked)
        limit = e.get("within", 3)
        out.append({"kind": "expect", "route": e["route"], "within": limit, "rank": rank, "in_blocked": blocked,
                    "ok": rank is not None and rank <= limit})
    for f in trip.get("forbid", []):
        before = f.get("depart_before")
        bad = [i + 1 for i, c in enumerate(r.options)
               if any(_leg_matches(f, l) and (not before or l.depart_hm < before) for l in _route(c))]
        out.append({"kind": "forbid", "leg": f, "offered_at_ranks": bad, "ok": not bad})
    return out


def run(only: list[str] | None = None, base: date | None = None) -> dict:
    from .eligibility import load_rules
    from .ops.journeys import run_plan
    from .search import timetable_info
    spec = load()
    places = spec["places"]
    rows = []
    for trip in spec["trips"]:
        if only and trip["id"] not in only:
            continue
        when = trip_time(trip, base)
        o, d = places[trip["from"]], places[trip["to"]]
        t0 = time.monotonic()
        try:
            r = run_plan({"lat": o["at"][0], "lon": o["at"][1]}, {"lat": d["at"][0], "lon": d["at"][1]}, when,
                         trip.get("preference", "balanced"), None, trip.get("pace", 1.0), trip.get("bike", "conventional"))
        except Exception as e:  # noqa: BLE001  one broken trip must not hide the others
            rows.append({"id": trip["id"], "depart_at": when.isoformat(), "ok": False, "error": repr(e), "checks": []})
            continue
        checks = check(trip, r)
        rows.append({
            "id": trip["id"], "from": o["label"], "to": d["label"], "depart_at": when.isoformat(),
            "preference": trip.get("preference", "balanced"), "ok": all(c["ok"] for c in checks), "checks": checks,
            "options": [describe(c) for c in r.options[:6]], "blocked": [describe(c) for c in r.blocked[:3]],
            "elapsed_s": round(time.monotonic() - t0, 2),
            "timetable_calls": r.stats.get("timetable_calls"), "local_journeys": r.stats.get("local_journeys"),
        })
    return {"ran_at": datetime.now(LONDON).isoformat(timespec="seconds"), "rule_pack": load_rules()["version"],
            "timetable": timetable_info(), "passed": sum(r["ok"] for r in rows), "total": len(rows), "trips": rows}


def render(res: dict) -> str:
    tt = res.get("timetable") or {}
    lines = [f"# Routing benchmark: {res['passed']}/{res['total']} passed", "",
             f"Ran {res['ran_at']}. Rules {res['rule_pack']}. Timetable: {tt.get('summary', 'none')}.", ""]
    for t in res["trips"]:
        lines.append(f"## {'PASS' if t['ok'] else 'FAIL'} {t['id']} ({t['depart_at'][:16]}, {t.get('preference', '')})")
        if t.get("error"):
            lines += [f"Error: {t['error']}", ""]
            continue
        lines.append(f"{t['from']} -> {t['to']}. {t['elapsed_s']} s, {t['timetable_calls']} TfL timetable calls, "
                     f"{t.get('local_journeys') or 0} local journeys.")
        for c in t["checks"]:
            if c["kind"] == "expect":
                want = " then ".join(f"{_fmt(l.get('line'))} {_fmt(l.get('board'))} -> {_fmt(l.get('alight'))}" for l in c["route"])
                where = f"rank {c['rank']}" if c["rank"] else ("only under not possible" if c["in_blocked"] else "not found")
                lines.append(f"- {'ok' if c['ok'] else 'MISS'}: expect {want} within {c['within']}: {where}")
            else:
                lines.append(f"- {'ok' if c['ok'] else 'OFFERED'}: never offer {c['leg']}"
                             + (f" (offered at {c['offered_at_ranks']})" if c["offered_at_ranks"] else ""))
        lines += ["", "Options:"] + [f"{i + 1}. {o}" for i, o in enumerate(t["options"])]
        if t["blocked"]:
            lines += ["", "Not possible:"] + [f"- {b}" for b in t["blocked"]]
        lines.append("")
    return "\n".join(lines)


def _fmt(v) -> str:
    return "/".join(v) if isinstance(v, list) else str(v or "any")


def add_trip(trip: dict, places: dict | None = None) -> dict:
    """Append a trip (and any new places) to trips.json. Ids must be unique."""
    spec = load()
    if any(t["id"] == trip["id"] for t in spec["trips"]):
        raise ValueError(f"trip id {trip['id']} already exists")
    for k, v in (places or {}).items():
        spec["places"].setdefault(k, v)
    for end in ("from", "to"):
        if trip[end] not in spec["places"]:
            raise ValueError(f"unknown place {trip[end]}; pass it in places")
    spec["trips"].append(trip)
    TRIPS.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
    return trip
