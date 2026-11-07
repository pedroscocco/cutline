"""Shared argument types and resolvers for ops.

Agents pass locations and stations as strings; these helpers turn them into
coordinates / native station ids and report how they were resolved.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from .. import saved
from ..adapters import places, tfl
from ..calendar import LONDON

Location = Annotated[str, Field(
    description="A place: 'lat,lon' (e.g. '51.556,-0.1176'), a London place/street/POI name, "
                "a station name or a postcode. Names are resolved with TfL place search.")]
StationRef = Annotated[str, Field(
    description="A station: NaPTAN id (e.g. '910GHGHI', '940GZZLUSTD') or a station name "
                "(e.g. 'Highbury & Islington').")]
When = Annotated[str | None, Field(
    description="Departure time in London local time, ISO format ('2026-11-07T10:00'). "
                "Omit or 'now' for now.")]
Preference = Annotated[Literal["balanced", "least_cycling", "fastest", "fewest_changes"], Field(
    description="How to rank options. least_cycling: minimise riding (rain, tired, long trips). "
                "fastest: earliest arrival. fewest_changes: fewest train changes. "
                "balanced: time plus a penalty per cycling minute and per change.")]
Bike = Annotated[Literal["conventional", "ebike"], Field(
    description="conventional = full-size non-electric bike; ebike = non-folding e-bike "
                "(banned on TfL rail).")]
Pace = Annotated[float, Field(ge=0.6, le=2.0, description="Cycling time multiplier vs the router "
                                                          "default; 1.2 = a rider 20% slower.")]

_LATLON = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


class ResolveError(ValueError):
    pass


def search_places_raw(q: str, limit: int = 8, session: str | None = None) -> list[dict]:
    return places.search(q, limit, session)["results"]


COVERAGE = "Cutline covers Greater London for now"


def resolve_location(s: str) -> dict:
    if (mine := saved.by_name(s)) is not None:
        return {"label": mine["label"], "lat": mine["lat"], "lon": mine["lon"], "resolved_by": "saved place", "name": mine["name"]}
    if m := _LATLON.match(s):
        lat, lon = float(m.group(1)), float(m.group(2))
        if not places.in_london(lat, lon):
            raise ResolveError(f"{s} is outside the area. {COVERAGE}.")
        return {"label": s.strip(), "lat": lat, "lon": lon, "resolved_by": "coordinates"}
    hits = search_places_raw(s, limit=3)
    if not hits:
        raise ResolveError(f"no place found for '{s}' in Greater London; try 'lat,lon' or a more specific name")
    top = hits[0]
    if top.get("lat") is None:
        d = places.google_details(top["place_id"], None)
        if not d:
            raise ResolveError(f"could not locate '{s}'")
        top = {**top, **d}
    return {**top, "resolved_by": top.get("provider", "place search"), "query": s,
            "alternatives": [h["label"] for h in hits[1:]]}


def _norm(name: str) -> str:
    n = name.lower().replace("&", "and")
    n = re.sub(r"\b(rail|underground|dlr|station|london)\b", " ", n)
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def resolve_station(s: str) -> dict:
    idx = tfl.station_index()
    by_id = {e["stop"].id: e for e in idx}
    if s.strip().upper() in by_id:
        return by_id[s.strip().upper()]
    want = _norm(s)
    exact = [e for e in idx if _norm(e["stop"].name) == want]
    pool = exact or [e for e in idx if want and want in _norm(e["stop"].name)]
    if not pool:
        raise ResolveError(f"no station matches '{s}'")
    # Prefer rail (910G) over Underground (940G) ids when names tie, and shorter names.
    pool.sort(key=lambda e: (not e["stop"].id.startswith("910G"), len(e["stop"].name)))
    return pool[0]


def station_json(e: dict) -> dict:
    return {"id": e["stop"].id, "name": e["stop"].name, "lat": e["stop"].lat, "lon": e["stop"].lon,
            "modes": sorted(e["modes"]), "lines": sorted(e["lines"])}


def parse_when(s: str | None) -> datetime:
    if not s or s.strip().lower() == "now":
        return datetime.now(LONDON)
    d = datetime.fromisoformat(s.strip())
    return d.replace(tzinfo=LONDON) if d.tzinfo is None else d.astimezone(LONDON)
