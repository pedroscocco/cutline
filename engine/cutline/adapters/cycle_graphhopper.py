"""Cycle-leg adapter: self-hosted GraphHopper on a Geofabrik OSM extract.

Only this module knows GraphHopper's API. The rest of the spike sees
``CycleLeg`` objects with provenance (engine version, OSM data timestamp).
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache

from ..model import CycleLeg, Provenance

GH_URL = os.environ.get("CUTLINE_GRAPHHOPPER_URL", "http://localhost:8989")


@lru_cache(maxsize=1)
def engine_info() -> dict:
    with urllib.request.urlopen(f"{GH_URL}/info", timeout=10) as r:
        info = json.loads(r.read())
    return {"engine": "graphhopper", "version": info.get("version"),
            "osm_data_date": info.get("data_date") or info.get("import_date"),
            "profile": "bike (stock bike.json custom model, no elevation)",
            "osm_extract": "Geofabrik greater-london-latest.osm.pbf",
            "licence": "OSM data (c) OpenStreetMap contributors, ODbL"}


@lru_cache(maxsize=4096)
def _route(a: tuple[float, float], b: tuple[float, float]) -> dict:
    q = urllib.parse.urlencode([("point", f"{a[0]},{a[1]}"), ("point", f"{b[0]},{b[1]}"),
                                ("profile", "bike"), ("points_encoded", "false"),
                                ("instructions", "false"), ("calc_points", "true")])
    with urllib.request.urlopen(f"{GH_URL}/route?{q}", timeout=30) as r:
        return json.loads(r.read())


def cycle(a: tuple[float, float], b: tuple[float, float], from_name: str, to_name: str) -> CycleLeg | None:
    try:
        body = _route((round(a[0], 6), round(a[1], 6)), (round(b[0], 6), round(b[1], 6)))
    except Exception:
        return None
    if not body.get("paths"):
        return None
    p = body["paths"][0]
    coords = [(lat, lon) for lon, lat in p["points"]["coordinates"]]
    prov = Provenance("graphhopper", datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      {**engine_info(), "from": a, "to": b})
    return CycleLeg(from_name, to_name, p["distance"], p["time"] / 1000, coords, prov)


def cycle_many(origin: tuple[float, float], targets: list[tuple[tuple[float, float], str]],
               origin_name: str, reverse: bool = False) -> list[CycleLeg | None]:
    """One-to-many legs. GraphHopper's /matrix is a paid feature on the hosted
    API; the self-hosted spike just fans out /route calls (CH makes each ~ms)."""
    def one(t):
        xy, name = t
        return cycle(xy, origin, name, origin_name) if reverse else cycle(origin, xy, origin_name, name)
    with ThreadPoolExecutor(max_workers=8) as ex:
        return list(ex.map(one, targets))
