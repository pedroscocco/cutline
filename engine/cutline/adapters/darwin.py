"""National Rail live departures (Darwin), through Rail Data Marketplace's documented
Live Departure Board API (LDBWS REST, ``x-apikey`` header, key ``RDM_LDB_KEY`` in
``engine/.env.local``). Open licence; attribute "National Rail".

Covers every National Rail operator, the Overground and the Elizabeth line. Used only
for the top options leaving within the hour, one call per boarding station.
"""

from __future__ import annotations

import os
import urllib.parse

from . import tfl  # noqa: F401  loads engine/.env.local
from ..http import get_json

BASE = "https://api1.raildata.org.uk/1010-live-departure-board-dep1_2/LDBWS/api/20220120"


def available() -> bool:
    return bool(os.environ.get("RDM_LDB_KEY"))


def departures(crs: str, *, to_crs: str | None = None, offset_min: int = 0,
               window_min: int = 60) -> tuple[list[dict], dict]:
    """Departures from ``crs`` with scheduled times in [now + offset, now + offset + window],
    optionally only trains that call at ``to_crs``. Each service has std, etd ("On time",
    "HH:MM", "Delayed", "Cancelled"), platform, operatorCode, isCancelled, cancelReason,
    delayReason and its later calling points. 30 s cache."""
    key = os.environ.get("RDM_LDB_KEY")
    if not key:
        raise RuntimeError("RDM_LDB_KEY is not set")
    q = {"numRows": 10, "timeOffset": max(-120, min(119, offset_min)), "timeWindow": max(1, min(120, window_min))}
    if to_crs:
        q |= {"filterCrs": to_crs, "filterType": "to"}
    body, meta = get_json(f"{BASE}/GetDepBoardWithDetails/{crs}?{urllib.parse.urlencode(q)}",
                          max_age_s=30, timeout=8, headers={"x-apikey": key})
    if not isinstance(body, dict) or "_http_error" in body:
        err = (f"{body.get('_http_error')} {str(body.get('_body', ''))[:160]}" if isinstance(body, dict) else str(body)[:160])
        raise RuntimeError(f"Live Departure Board {crs} to {to_crs}: {err}")
    return body.get("trainServices") or [], meta
