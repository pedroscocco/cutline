"""TfL Unified API adapter (documented public API, optional TFL_APP_KEY).

Three roles, kept separate:

* ``stations_near`` - candidate station discovery (StopPoint radius search).
* ``rail_journeys`` - the spike's *timetable adapter*: concrete scheduled
  station-to-station rail journeys from Journey Planner, restricted to rail
  modes. TfL's bulk TransXChange feed does not include Overground/National Rail,
  and Line/Timetable returns nothing for Overground lines (checked 2026-11-02),
  so the planner is the only keyless TfL source of concrete Overground trips.
  Limitation: it does not expose a train UID or intermediate call times.
* ``tfl_bike_journeys`` - approach B: TfL's own planner with
  cyclePreference=TakeOnTransport, used as a black-box comparator.
"""

from __future__ import annotations

import os
import urllib.parse
from datetime import datetime
from functools import lru_cache

from ..calendar import LONDON
from ..http import get_json
from ..model import Provenance, Stop, TransitLeg

BASE = "https://api.tfl.gov.uk"
RAIL_MODES = ["overground", "elizabeth-line", "dlr", "tube", "national-rail"]
MODE_ALIASES = {"elizabeth-line": "elizabeth-line"}


def _load_env_local() -> None:
    """Pick up secrets from spike/.env.local (gitignored) without a dependency."""
    from pathlib import Path
    f = Path(__file__).resolve().parents[2] / ".env.local"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env_local()


def _url(path: str, params: dict | None = None) -> str:
    params = dict(params or {})
    if key := os.environ.get("TFL_APP_KEY"):
        params["app_key"] = key
    q = urllib.parse.urlencode(params)
    return f"{BASE}{path}" + (f"?{q}" if q else "")


# ------------------------------------------------------------------ stations
_registry: dict[str, Stop] = {}


@lru_cache(maxsize=64)
def _line_stops(line_id: str) -> None:
    body, _ = get_json(_url(f"/Line/{line_id}/StopPoints"))
    if isinstance(body, list):
        for s in body:
            _registry.setdefault(s["naptanId"], Stop(s["naptanId"], s["commonName"], s["lat"], s["lon"]))


def coords(stop_id: str) -> tuple[float, float] | None:
    if stop_id not in _registry:
        for line in ("weaver", "elizabeth", "thameslink", "great-northern", "dlr", "jubilee",
                     "mildmay", "windrush", "suffragette", "lioness", "liberty"):
            _line_stops(line)
            if stop_id in _registry:
                break
    s = _registry.get(stop_id)
    return (s.lat, s.lon) if s else None


@lru_cache(maxsize=1)
def station_index() -> list[dict]:
    """All rail-mode stations in TfL's line topology, keyed by native NaPTAN id.

    Built from Line/Mode/{mode} + Line/{id}/StopPoints (cached). Using the
    line topology rather than StopPoint radius search keeps the line/mode
    membership explicit and avoids the radius endpoint's timeouts.
    """
    by_id: dict[str, dict] = {}
    for mode in RAIL_MODES:
        lines, _ = get_json(_url(f"/Line/Mode/{mode}"))
        for line in lines if isinstance(lines, list) else []:
            stops, meta = get_json(_url(f"/Line/{line['id']}/StopPoints"))
            for s in stops if isinstance(stops, list) else []:
                sid = s["naptanId"]
                if not sid.startswith(("910G", "940G")):
                    continue
                e = by_id.setdefault(sid, {"stop": Stop(sid, s["commonName"], s["lat"], s["lon"]),
                                           "modes": set(), "lines": set(), "meta": meta})
                e["modes"].add(mode)
                e["lines"].add(line["id"])
                _registry.setdefault(sid, e["stop"])
    return list(by_id.values())


@lru_cache(maxsize=1)
def _line_modes() -> dict[str, str]:
    out = {}
    for mode in RAIL_MODES:
        lines, _ = get_json(_url(f"/Line/Mode/{mode}"))
        for line in lines if isinstance(lines, list) else []:
            out[line["id"]] = mode
    return out


@lru_cache(maxsize=1)
def line_names() -> dict[str, str]:
    """Display name per line id ('elizabeth' -> 'Elizabeth line')."""
    out = {}
    for mode in RAIL_MODES:
        lines, _ = get_json(_url(f"/Line/Mode/{mode}"))
        for line in lines if isinstance(lines, list) else []:
            out[line["id"]] = line.get("name") or line["id"]
    return out


def line_mode(line_id: str) -> str | None:
    """TfL mode for a line id (e.g. 'mildmay' -> 'overground')."""
    return _line_modes().get(line_id)


def stations_near(lat: float, lon: float, radius_m: int) -> list[dict]:
    from math import asin, cos, radians, sin, sqrt
    out = []
    for e in station_index():
        s = e["stop"]
        dlat, dlon = radians(s.lat - lat), radians(s.lon - lon)
        h = sin(dlat / 2) ** 2 + cos(radians(lat)) * cos(radians(s.lat)) * sin(dlon / 2) ** 2
        dist = 6371000 * 2 * asin(sqrt(h))
        if dist <= radius_m:
            out.append({**e, "crow_m": dist})
    return sorted(out, key=lambda e: e["crow_m"])


# ----------------------------------------------------------- journey planner
def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=LONDON)


def _stop_from_point(p: dict) -> Stop:
    sid = p.get("naptanId") or p.get("id") or p.get("stationId") or "?"
    lat, lon = p.get("lat"), p.get("lon")
    if lat is None and (xy := coords(sid)):
        lat, lon = xy
    stop = Stop(sid, p.get("commonName") or p.get("name") or sid, lat or 0.0, lon or 0.0)
    if lat:
        _registry.setdefault(sid, stop)
    return stop


def _line_string(l: dict) -> list[tuple[float, float]]:
    import json as _json
    try:
        return [(a, b) for a, b in _json.loads(l.get("path", {}).get("lineString") or "[]")]
    except (ValueError, TypeError):
        return []


def _max_age(t: datetime) -> float:
    """Short cache for near-term (live-ish) plans, longer for future days."""
    ahead = (t - datetime.now(LONDON)).total_seconds()
    return 120 if ahead < 3 * 3600 else 6 * 3600


def _parse_journey(j: dict, meta: dict) -> dict:
    legs = []
    for l in j["legs"]:
        mode = l["mode"]["id"]
        if mode in RAIL_MODES:
            ro = (l.get("routeOptions") or [{}])[0]
            board = _stop_from_point(l["departurePoint"])
            alight = _stop_from_point(l["arrivalPoint"])
            calls = [_stop_from_point(p) for p in l.get("path", {}).get("stopPoints", [])]
            stops = [board] + [c for c in calls if c.id != board.id]
            if stops[-1].id != alight.id:
                stops.append(alight)
            legs.append(TransitLeg(
                mode=mode,
                line_id=(ro.get("lineIdentifier") or {}).get("id", "?"),
                line_name=ro.get("name", "?"),
                direction=", ".join(ro.get("directions") or []),
                board=board, alight=alight, stops=stops,
                depart=_dt(l["departureTime"]), arrive=_dt(l["arrivalTime"]),
                service_ref=None,
                provenance=Provenance("tfl-journey-planner", meta["retrieved_at"],
                                      {"url": meta["url"], "scheduled_departure": l.get("scheduledDepartureTime"),
                                       "board_naptan": board.id, "alight_naptan": alight.id}),
                disrupted=bool(l.get("isDisrupted")),
                geometry=_line_string(l),
            ))
        else:
            legs.append({"mode": mode, "minutes": l.get("duration", 0),
                         "from": l["departurePoint"].get("commonName"), "to": l["arrivalPoint"].get("commonName"),
                         "depart": _dt(l["departureTime"]), "arrive": _dt(l["arrivalTime"]),
                         "distance_m": l.get("distance")})
    return {"depart": _dt(j["startDateTime"]), "arrive": _dt(j["arrivalDateTime"]),
            "duration_min": j["duration"], "legs": legs, "meta": meta}


def rail_journeys(board_id: str, alight_id: str, depart_at: datetime, max_changes: int = 1) -> list[dict]:
    t = depart_at.astimezone(LONDON)
    body, meta = get_json(_url(f"/Journey/JourneyResults/{board_id}/to/{alight_id}", {
        "date": t.strftime("%Y%m%d"), "time": t.strftime("%H%M"), "timeIs": "Departing",
        "mode": ",".join(RAIL_MODES + ["walking"]), "walkingSpeed": "Average",
        "maxTransferMinutes": 10, "alternativeWalking": "false"}), max_age_s=_max_age(t), timeout=12)
    if isinstance(body, dict) and "_http_error" in body:
        return None  # timetable unavailable: caller must not invent a service
    if not isinstance(body, dict) or "journeys" not in body:
        return []
    out = []
    for j in body["journeys"]:
        parsed = _parse_journey(j, meta)
        transit = [l for l in parsed["legs"] if isinstance(l, TransitLeg)]
        if not transit or len(transit) - 1 > max_changes:
            continue
        # Station-to-station request: walking may only appear inside an interchange.
        if any(isinstance(l, dict) and l["minutes"] > 10 for l in parsed["legs"]):
            continue
        out.append(parsed)
    return out


def tfl_bike_journeys(o: tuple[float, float], d: tuple[float, float], depart_at: datetime) -> tuple[list[dict], dict]:
    """Approach B: TfL's planner, cycle + rail, bike carried on transport."""
    t = depart_at.astimezone(LONDON)
    body, meta = get_json(_url(f"/Journey/JourneyResults/{o[0]:.5f},{o[1]:.5f}/to/{d[0]:.5f},{d[1]:.5f}", {
        "date": t.strftime("%Y%m%d"), "time": t.strftime("%H%M"), "timeIs": "Departing",
        "mode": ",".join(RAIL_MODES + ["cycle"]), "cyclePreference": "TakeOnTransport"}), max_age_s=_max_age(t))
    if not isinstance(body, dict) or "journeys" not in body:
        return [], meta
    return [_parse_journey(j, meta) for j in body["journeys"]], meta


# ------------------------------------------------------------ live + stations
def line_status(line_ids: list[str]) -> dict[str, dict]:
    """Current status per line (TfL Line/{ids}/Status). Live data: 60 s cache."""
    ids = sorted({i for i in line_ids if i and i != "?"})
    if not ids:
        return {}
    body, meta = get_json(_url(f"/Line/{','.join(ids)}/Status"), max_age_s=60)
    out = {}
    for line in body if isinstance(body, list) else []:
        sts = line.get("lineStatuses") or []
        worst = min(sts, key=lambda x: x.get("statusSeverity", 10)) if sts else {}
        out[line["id"]] = {"severity": worst.get("statusSeverity", 10),
                           "status": worst.get("statusSeverityDescription", "Unknown"),
                           "reason": worst.get("reason"), "retrieved_at": meta["retrieved_at"]}
    return out


def planned_status(line_ids: list[str], start: datetime, end: datetime) -> dict[str, list[dict]]:
    """Statuses TfL has announced for a future period per line (planned closures, part
    closures, strikes). Layer 2 for lines planned from a typical timetable. 30 min cache."""
    ids = sorted({i for i in line_ids if i and i != "?"})
    if not ids:
        return {}
    f = lambda t: t.astimezone(LONDON).strftime("%Y-%m-%dT%H:%M")
    body, meta = get_json(_url(f"/Line/{','.join(ids)}/Status/{f(start)}/to/{f(end)}"), max_age_s=1800)
    out: dict[str, list[dict]] = {}
    for line in body if isinstance(body, list) else []:
        for st in line.get("lineStatuses") or []:
            if st.get("statusSeverity", 10) == 10:
                continue
            out.setdefault(line["id"], []).append({
                "severity": st.get("statusSeverity"), "status": st.get("statusSeverityDescription"),
                "reason": st.get("reason"), "retrieved_at": meta["retrieved_at"],
                "periods": [(v.get("fromDate"), v.get("toDate")) for v in st.get("validityPeriods") or []]})
    return out


def arrivals(stop_id: str) -> tuple[list[dict], dict]:
    """Live predictions at a station (Tube, DLR, Overground, Elizabeth line). 30 s cache."""
    body, meta = get_json(_url(f"/StopPoint/{stop_id}/Arrivals"), max_age_s=30, timeout=8)
    return (body if isinstance(body, list) else []), meta


FACILITY_KEYS = {"Lifts": "lifts", "Escalators": "escalators", "Gates": "gates", "Bridge": "bridge",
                 "Boarding Ramps": "boarding_ramps", "Ticket Halls": "ticket_halls"}


def station_facilities(stop_id: str) -> dict:
    """Station facility facts from TfL StopPoint (cached 30 days).

    Informational only: lifts or step-free access do NOT imply that a bicycle
    may be taken through the station.
    """
    body, meta = get_json(_url(f"/StopPoint/{stop_id}"), max_age_s=30 * 86400)
    if not isinstance(body, dict) or "_http_error" in body:
        return {}
    facts = {}
    for p in body.get("additionalProperties", []):
        if p.get("category") == "Facility" and p.get("key") in FACILITY_KEYS:
            facts[FACILITY_KEYS[p["key"]]] = p.get("value")
    return {"facts": facts, "source": "TfL StopPoint", "retrieved_at": meta["retrieved_at"]} if facts else {}
