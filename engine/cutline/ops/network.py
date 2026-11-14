"""Building-block ops: everything the planner does, callable on its own."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from ..adapters import cycle_graphhopper as gh
from ..adapters import tfl
from ..calendar import LONDON, day_label, is_restricted_day
from ..eligibility import Evaluator, load_rules
from ..model import BikeClass, Provenance, Stop, TransitLeg, worst
from ..search import Planner, SearchParams, timetable_info
from ..serialize import CYCLE_COLOUR, decimate, iso, rule_sources
from .common import (Bike, Location, Pace, StationRef, When, parse_when, resolve_location, resolve_station,
                     station_json)
from .registry import op


def _ev() -> Evaluator:
    return Evaluator(load_rules(), coords=tfl.coords)


def _eligibility_json(el) -> dict:
    return {"decision": el.decision.value, "summary": el.summary,
            "best_guess": el.best_guess.value if el.best_guess else None,
            "best_guess_reason": el.best_guess_reason, "sources": rule_sources(el),
            "trace": [{"rule": t.rule_id, "effect": t.effect, "result": t.result, "reason": t.reason}
                      for t in el.trace]}


@op("network", title="Stations reachable by bike")
def find_stations_near(
    location: Location,
    max_cycle_min: Annotated[float, Field(gt=0, le=40, description="Maximum cycling minutes to the station.")] = 15,
    bike: Bike = "conventional",
    pace: Pace = 1.0,
    only_bike_capable: Annotated[bool, Field(description="Only stations with at least one line that can ever carry this bike.")] = True,
    limit: Annotated[int, Field(ge=1, le=60)] = 15,
) -> dict:
    """Rail/Overground/Tube/DLR stations within a cycling time of a place, nearest first, with lines and bike capability."""
    p = resolve_location(location)
    ev = _ev()
    b = BikeClass(bike)
    radius = int(max_cycle_min * 330)  # ~20 km/h crow-fly upper bound
    found = tfl.stations_near(p["lat"], p["lon"], radius)
    rows = []
    for f in found:
        capable = sorted({l for m in f["modes"] for l in f["lines"] if ev.may_permit(m, l, b, f["stop"].id)})
        if only_bike_capable and not capable:
            continue
        rows.append((f, capable))
    legs = gh.cycle_many((p["lat"], p["lon"]), [((f["stop"].lat, f["stop"].lon), f["stop"].name) for f, _ in rows], "here")
    out = []
    for (f, capable), leg in zip(rows, legs):
        if not leg:
            continue
        mins = leg.duration_s / 60 * pace
        if mins <= max_cycle_min:
            out.append(station_json(f) | {"cycle_min": round(mins, 1), "cycle_km": round(leg.distance_m / 1000, 2),
                                          "bike_capable_lines": capable})
    out.sort(key=lambda r: r["cycle_min"])
    return {"from": {k: p[k] for k in ("label", "lat", "lon")}, "stations": out[:limit],
            "note": "bike_capable_lines = lines where some rule could allow this bike; check a specific train with check_bike_rule or train_options."}


@op("network", title="Cycle route")
def cycle_route(
    origin: Location,
    destination: Location,
    pace: Pace = 1.0,
    include_geometry: Annotated[bool, Field(description="Include the route polyline as [lat, lon] pairs.")] = False,
) -> dict:
    """Bike route between two places (self-hosted GraphHopper on OpenStreetMap)."""
    o, d = resolve_location(origin), resolve_location(destination)
    leg = gh.cycle((o["lat"], o["lon"]), (d["lat"], d["lon"]), o["label"], d["label"])
    if not leg:
        return {"error": "no cycle route found"}
    out = {"from": o["label"], "to": d["label"], "minutes": round(leg.duration_s / 60 * pace, 1),
           "km": round(leg.distance_m / 1000, 2), "engine": leg.provenance.detail,
           "attribution": "© OpenStreetMap contributors"}
    if include_geometry:
        out["polyline"] = decimate(leg.geometry)
        out["colour"] = CYCLE_COLOUR
    return out


@op("network", title="Train options between stations")
def train_options(
    from_station: StationRef,
    to_station: StationRef,
    depart_at: When = None,
    bike: Bike = "conventional",
    max_changes: Annotated[int, Field(ge=0, le=2)] = 1,
) -> dict:
    """Concrete scheduled trains between two stations after a time, each leg checked against the bike rules.

    National Rail, Overground and Elizabeth line trains come from the local timetable
    (with planned works applied); Tube and DLR from TfL. Beyond the timetable's horizon,
    the same weekday's trains are used and marked estimated.
    """
    a, b = resolve_station(from_station), resolve_station(to_station)
    when = parse_when(depart_at)
    planner = Planner(SearchParams(max_changes=max_changes))
    journeys, estimated = planner.station_journeys(a["stop"].id, b["stop"].id, when)
    ev, bk = _ev(), BikeClass(bike)
    out = []
    for j in journeys or []:
        legs = [l for l in j["legs"] if isinstance(l, TransitLeg)]
        rows, decisions = [], []
        for i, l in enumerate(legs):
            el = ev.evaluate(l, bk)
            decisions.append(el.decision)
            row = {"line": l.line_name, "line_id": l.line_id, "mode": l.mode, "direction": l.direction,
                   "from": l.board.name, "from_id": l.board.id, "to": l.alight.name, "to_id": l.alight.id,
                   "depart": iso(l.depart), "arrive": iso(l.arrive), "calls": [s.name for s in l.stops],
                   "estimated": l.estimated, "disrupted": l.disrupted, "bike": _eligibility_json(el) | {"trace": None}}
            if i + 1 < len(legs) and (ic := ev.evaluate_interchange(l, legs[i + 1], bk)):
                decisions.append(ic.decision)
                row["interchange_rule"] = {"decision": ic.decision.value, "summary": ic.summary}
            rows.append(row)
        out.append({"depart": iso(j["depart"]), "arrive": iso(j["arrive"]), "bike_decision": worst(decisions).value,
                    "legs": rows})
    return {"from": station_json(a), "to": station_json(b), "after": iso(when), "estimated": estimated,
            "timetable_available": journeys is not None, "journeys": out}


@op("network", title="Station information")
def station_info(station: StationRef) -> dict:
    """Station id, lines, modes and facility facts (lifts, escalators, gates, ramps). Facilities are informational, never bike permission."""
    e = resolve_station(station)
    return station_json(e) | {"facilities": tfl.station_facilities(e["stop"].id) or None}


@op("rules", title="Check a bike rule for a train leg")
def check_bike_rule(
    line: Annotated[str, Field(description="TfL line id, e.g. 'mildmay', 'weaver', 'elizabeth', 'thameslink', 'jubilee'.")],
    stops: Annotated[list[StationRef], Field(min_length=2, description="Ordered calls the rider is on board for: board station first, alight station last; include intermediate calls if known.")],
    depart: Annotated[str, Field(description="Board time, London local ISO ('2026-11-04T08:20').")],
    arrive: Annotated[str, Field(description="Alight time, London local ISO.")],
    bike: Bike = "conventional",
    mode: Annotated[Literal["overground", "elizabeth-line", "dlr", "tube", "national-rail"] | None, Field(description="Mode; inferred from the line if omitted.")] = None,
) -> dict:
    """Decide whether a bike may ride a specific train leg, with the matched rules, reasons and sources.

    Returns allowed / allowed_but_not_guaranteed / unknown / not_allowed. For
    unknown caused by a missing train time, `best_guess` gives the decision
    from estimated times.
    """
    resolved = [resolve_station(s) for s in stops]
    m = mode or tfl.line_mode(line)
    if not m:
        return {"error": f"unknown line '{line}'; pass mode explicitly"}
    st = [e["stop"] for e in resolved]
    leg = TransitLeg(m, line, line, "", st[0], st[-1], st, parse_when(depart), parse_when(arrive), None,
                     Provenance("caller", datetime.now(LONDON).isoformat(timespec="seconds")))
    el = _ev().evaluate(leg, BikeClass(bike))
    return {"line": line, "mode": m, "stops": [s.name for s in st], "day_type": day_label(leg.depart),
            **_eligibility_json(el)}


@op("rules", title="List bike rules")
def list_bike_rules(
    mode: Annotated[str | None, Field(description="Filter by mode, e.g. 'overground', 'national-rail'.")] = None,
    line: Annotated[str | None, Field(description="Filter by line id, e.g. 'thameslink'.")] = None,
) -> dict:
    """The rule pack: what Cutline knows about where and when bikes are allowed, with sources and check dates."""
    pack = load_rules()
    rows = []
    for r in pack["rules"]:
        if mode and mode not in r.get("modes", []):
            continue
        if line and "lines" in r and line not in r["lines"]:
            continue
        src = pack["sources"].get(r["source"], {})
        rows.append({"id": r["id"], "kind": r["kind"], "modes": r.get("modes"), "lines": r.get("lines"),
                     "bike_classes": r.get("bike_classes"), "window": r.get("window"), "text": r["text"],
                     "interpretation": r.get("interpretation"), "source": src.get("url"), "checked": src.get("checked")})
    return {"rule_pack": pack["version"], "count": len(rows), "rules": rows,
            "coverage": "TfL Overground, Elizabeth line, DLR, Tube (listed sections), Thameslink, Great Northern. Other operators are 'unknown'."}


def _hm_min(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


@op("rules", title="Bike windows for a day")
def bike_windows(
    mode: Annotated[Literal["overground", "elizabeth-line", "dlr", "tube", "national-rail"], Field(description="Mode to summarise.")] = "overground",
    line: Annotated[str | None, Field(description="Optional TfL line id, e.g. 'thameslink'.")] = None,
    date: Annotated[str | None, Field(description="London local date 'YYYY-MM-DD'; omit for today.")] = None,
    at: Annotated[str | None, Field(description="London local time 'HH:MM' to report status for; omit for now, or for 00:00 on another day.")] = None,
) -> dict:
    """When a non-folding conventional bike is allowed on a mode or line on a given day, and the status at a time.

    Windows come from the rule pack. Rules anchored to a train's time at a
    station also vary by direction, so `conditional` says the windows are a
    guide: use check_bike_rule or train_options for a specific train.
    """
    pack = load_rules()
    now = datetime.now(LONDON)
    day = datetime.fromisoformat(date).date() if date else now.date()
    when = datetime.combine(day, datetime.min.time(), LONDON)
    restricted = is_restricted_day(when)
    rows = [r for r in pack["rules"] if r["kind"] == "restrict" and mode in r.get("modes", []) and "window" in r
            and (line is None or "lines" not in r or line in r["lines"]) and "conventional" in r.get("bike_classes", [])]
    spans = sorted({(r["window"]["from"], r["window"]["to"]) for r in rows}) if restricted else []
    conditional = any(r.get("anchor", {}).get("type") == "station_event" for r in rows)
    clock = at or (now.strftime("%H:%M") if day == now.date() else "00:00")
    t = _hm_min(clock)
    inside = next(((a, b) for a, b in spans if _hm_min(a) <= t < _hm_min(b)), None)
    ahead = next((a for a, _ in spans if _hm_min(a) > t), None)
    src = pack["sources"].get(rows[0]["source"], {}) if rows else {}
    return {"mode": mode, "line": line, "date": day.isoformat(), "day_type": day_label(when), "at": clock,
            "no_bikes": [{"from": a, "to": b} for a, b in spans], "conditional": conditional,
            "status": "not_allowed" if inside else "allowed",
            "allowed_until": ahead if not inside else None, "allowed_again_at": inside[1] if inside else None,
            "source": {"title": f"{src.get('publisher')}: {src.get('title')}" if src else None,
                       "url": src.get("url"), "checked": src.get("checked")}}


@op("live", title="Live line status")
def line_status(
    lines: Annotated[list[str], Field(min_length=1, description="TfL line ids, e.g. ['mildmay', 'weaver'].")],
) -> dict:
    """Current TfL service status and disruption reason per line."""
    return {"lines": tfl.line_status(lines)}


@op("system", title="Timetable status")
def timetable_status() -> dict:
    """The local rail timetable: source extract, when it was built, and the dates it covers day by day."""
    from .. import timetable
    i = timetable.info()
    if not i:
        return {"available": False, "fallback": "TfL Journey Planner for every station pair",
                "how": "Download NWR Schedule (full JSON) into engine/.cache/rdm/nwr-schedule/<date>/ and run 'cutline timetable build'."}
    return {"available": True} | i


@op("system", title="Service info")
def service_info() -> dict:
    """What this Cutline server covers, its data sources, versions and health."""
    try:
        cycle = {"ok": True, **gh.engine_info()}
    except Exception as e:  # noqa: BLE001
        cycle = {"ok": False, "error": str(e)}
    pack = load_rules()
    return {"service": "Cutline: bike + train routing for London", "cycle_router": cycle,
            "rule_pack": pack["version"], "rule_sources": list(pack["sources"].values()),
            "timetables": timetable_info(),
            "live": "TfL line status", "area": "Greater London",
            "semantics": "Definitely forbidden legs are never offered. Uncertain/unchecked options are labelled and ranked below confirmed ones."}
