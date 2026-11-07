"""Place search, London only. Providers, best first:

* Google Places (New) autocomplete + details, when GOOGLE_MAPS_API_KEY is set.
  Best for building and business names. Results are never cached (Google's terms).
* Photon, komoot's OpenStreetMap geocoder. The public server is a fair-use
  fallback, not production infrastructure.
* postcodes.io for full UK postcodes.
* TfL stations by name.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request

from ..http import get_json
from ..log import log
from . import tfl

# The cycle graph's extent (Geofabrik Greater London). Nothing outside it is routable.
LONDON = {"south": 51.283, "west": -0.518, "north": 51.698, "east": 0.369}
POSTCODE = re.compile(r"^\s*[A-Za-z]{1,2}\d[A-Za-z\d]?\s*\d[A-Za-z]{2}\s*$")


def in_london(lat: float, lon: float) -> bool:
    return LONDON["south"] <= lat <= LONDON["north"] and LONDON["west"] <= lon <= LONDON["east"]


def _key() -> str | None:
    return os.environ.get("GOOGLE_MAPS_API_KEY")


def google_enabled() -> bool:
    return bool(_key())


def _google(path: str, body: dict | None, fields: str | None = None) -> dict:
    url = f"https://places.googleapis.com/v1/{path}"
    headers = {"X-Goog-Api-Key": _key() or "", "Content-Type": "application/json"}
    if fields:
        headers["X-Goog-FieldMask"] = fields
    req = urllib.request.Request(url, headers=headers, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read())


def google_suggest(q: str, session: str | None) -> list[dict]:
    body = {"input": q, "languageCode": "en-GB", "includedRegionCodes": ["gb"],
            "locationRestriction": {"rectangle": {
                "low": {"latitude": LONDON["south"], "longitude": LONDON["west"]},
                "high": {"latitude": LONDON["north"], "longitude": LONDON["east"]}}}}
    if session:
        body["sessionToken"] = session
    out = []
    for s in _google("places:autocomplete", body).get("suggestions", []):
        p = s.get("placePrediction")
        if not p:
            continue
        f = p.get("structuredFormat", {})
        out.append({"label": f.get("mainText", {}).get("text") or p.get("text", {}).get("text"),
                    "sub": f.get("secondaryText", {}).get("text"), "type": "Place",
                    "place_id": p["placeId"], "lat": None, "lon": None, "provider": "google"})
    return out


def google_details(place_id: str, session: str | None) -> dict | None:
    path = f"places/{urllib.parse.quote(place_id)}" + (f"?sessionToken={urllib.parse.quote(session)}" if session else "")
    d = _google(path, None, "id,displayName,formattedAddress,location")
    loc = d.get("location") or {}
    if "latitude" not in loc:
        return None
    return {"label": (d.get("displayName") or {}).get("text"), "sub": d.get("formattedAddress"),
            "lat": loc["latitude"], "lon": loc["longitude"], "provider": "google"}


def photon(q: str, limit: int = 8) -> list[dict]:
    b = LONDON
    url = "https://photon.komoot.io/api/?" + urllib.parse.urlencode(
        {"q": q, "limit": limit, "lang": "en", "bbox": f"{b['west']},{b['south']},{b['east']},{b['north']}"})
    body, _ = get_json(url, max_age_s=86400, timeout=6)
    out = []
    for f in (body.get("features", []) if isinstance(body, dict) else []):
        p = f.get("properties", {})
        lon, lat = f["geometry"]["coordinates"]
        road = " ".join(x for x in (p.get("housenumber"), p.get("street")) if x)
        name = p.get("name") or road
        if not name:
            continue
        area = p.get("district") or p.get("locality") or p.get("city")
        sub = ", ".join(x for x in (road if road != name else None, area, p.get("postcode")) if x)
        out.append({"label": name, "sub": sub, "type": "Place", "lat": lat, "lon": lon, "provider": "photon"})
    return out


def postcode(q: str) -> list[dict]:
    if not POSTCODE.match(q):
        return []
    body, _ = get_json(f"https://api.postcodes.io/postcodes/{urllib.parse.quote(q.strip())}", max_age_s=30 * 86400, timeout=5)
    r = body.get("result") if isinstance(body, dict) else None
    if not r or r.get("latitude") is None:
        return []
    return [{"label": r["postcode"], "sub": r.get("admin_district"), "type": "Postcode",
             "lat": r["latitude"], "lon": r["longitude"], "provider": "postcodes.io"}]


def stations(q: str, limit: int = 3) -> list[dict]:
    n = q.lower().strip()
    if len(n) < 3:
        return []
    hits = []
    for e in tfl.station_index():
        name = re.sub(r" (Rail|Underground|DLR) Station$", "", e["stop"].name).replace("London ", "")
        if n in name.lower():
            hits.append((not name.lower().startswith(n), len(name), name, e))
    seen, out = set(), []
    for _, _, name, e in sorted(hits, key=lambda h: h[:3]):
        if name in seen or not in_london(e["stop"].lat, e["stop"].lon):
            continue
        seen.add(name)
        out.append({"label": name, "sub": "Station", "type": "Station", "lat": e["stop"].lat, "lon": e["stop"].lon, "provider": "tfl"})
    return out[:limit]


def search(q: str, limit: int = 8, session: str | None = None) -> dict:
    q = q.strip()
    if len(q) < 2:
        return {"results": [], "provider": None}
    t0 = time.monotonic()
    out: list[dict] = []
    provider = "photon"
    for fn in (lambda: postcode(q), lambda: stations(q)):
        try:
            out += fn()
        except Exception as e:  # noqa: BLE001
            log.warning("places: provider failed q=%r: %s", q, e)
    if google_enabled():
        try:
            out += google_suggest(q, session)
            provider = "google"
        except Exception as e:  # noqa: BLE001
            log.error("places: google failed q=%r: %s", q, e)
    if provider != "google":
        try:
            out += photon(q, limit)
        except Exception as e:  # noqa: BLE001
            log.error("places: photon failed q=%r: %s", q, e)
    seen, uniq = set(), []
    for r in out:
        if r["lat"] is not None and not in_london(r["lat"], r["lon"]):
            continue
        k = (r["label"] or "").lower()
        if k and k not in seen:
            seen.add(k)
            uniq.append(r)
    log.info("places q=%r provider=%s results=%d ms=%d", q, provider, len(uniq), (time.monotonic() - t0) * 1000)
    return {"results": uniq[:limit], "provider": provider,
            "attribution": "Powered by Google" if provider == "google" else "© OpenStreetMap contributors"}
