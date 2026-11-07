"""The rider's saved places: named, with an icon, editable.

Kept on the server so the app and agents share one list ("plan to Work" works from
MCP too). Stored as JSON under .state/, which holds the rider's own data and is
gitignored. Unlike .cache/, it must not be cleared casually.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .adapters import places

STORE = Path(os.environ.get("CUTLINE_SAVED_PLACES", Path(__file__).resolve().parents[1] / ".state/saved_places.json"))
MAX_PLACES = 50

# Mirrored in app/src/places.ts. Material icon names.
Icon = Literal["home", "work", "school", "fitness-center", "park", "local-cafe", "restaurant", "shopping-cart",
               "favorite", "star", "pedal-bike", "sports-soccer", "local-hospital", "local-library", "train", "flag"]


class SavedPlaceError(ValueError):
    """Safe to show the rider."""


def _read() -> list[dict]:
    try:
        return json.loads(STORE.read_text())["places"]
    except FileNotFoundError:
        return []


def _write(items: list[dict]) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    temp = STORE.with_suffix(f".{uuid4().hex}.tmp")
    temp.write_text(json.dumps({"places": items}, indent=1))
    temp.replace(STORE)


def listing() -> list[dict]:
    return _read()


def save(place_id: str | None, name: str, icon: str, lat: float, lon: float, label: str | None, sub: str | None) -> dict:
    name = name.strip()
    if not name:
        raise SavedPlaceError("A saved place needs a name.")
    if not places.in_london(lat, lon):
        raise SavedPlaceError("That place is outside Greater London.")
    items = _read()
    if any(p["name"].lower() == name.lower() and p["id"] != place_id for p in items):
        raise SavedPlaceError(f"You already have a place called {name}.")
    now = datetime.now(timezone.utc).isoformat()
    entry = {"name": name, "icon": icon, "lat": lat, "lon": lon, "label": label or name, "sub": sub, "updated_at": now}
    if place_id:
        for p in items:
            if p["id"] == place_id:
                p.update(entry)
                _write(items)
                return p
        raise SavedPlaceError("That saved place no longer exists.")
    if len(items) >= MAX_PLACES:
        raise SavedPlaceError(f"You can save up to {MAX_PLACES} places.")
    created = {"id": f"p-{uuid4().hex[:12]}", **entry}
    _write([*items, created])
    return created


def remove(place_id: str) -> dict:
    items = _read()
    kept = [p for p in items if p["id"] != place_id]
    if len(kept) == len(items):
        raise SavedPlaceError("That saved place no longer exists.")
    _write(kept)
    return {"removed": place_id}


def by_name(text: str) -> dict | None:
    """A saved place matching `text` by name, ignoring case and spacing."""
    want = re.sub(r"\s+", " ", text.strip().lower())
    return next((p for p in _read() if p["name"].lower() == want), None)
