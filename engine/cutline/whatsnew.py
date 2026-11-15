"""What's new: short notes on each change the rider can see, newest first.

Entries live in ``whatsnew/entries.json`` (committed) with their images beside it.
An entry names the in-app reports it resolves, so the app can tell the rider
"you reported this, it's fixed". The app shows the newest entry once, when its id
is new to that phone.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from . import reports

DIR = Path(__file__).resolve().parents[1] / "whatsnew"
ENTRIES = DIR / "entries.json"
IMAGE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}\.(jpg|png)$")


class WhatsNewError(ValueError):
    pass


def _read() -> list[dict]:
    if not ENTRIES.exists():
        return []
    return json.loads(ENTRIES.read_text())["entries"]


def _report(report_id: str) -> dict | None:
    """What the rider wrote and where it stands. None when the report is not on this server."""
    try:
        r = reports.detail(report_id)
    except reports.ReportError:
        return None
    note = " ".join((r.get("note") or "").split())
    return {"id": report_id, "filed": r["occurred_at"][:10], "note": note[:160] + ("…" if len(note) > 160 else ""),
            "status": r["status"], "resolution": r.get("resolution")}


def listing(limit: int = 20) -> dict:
    out = []
    for e in sorted(_read(), key=lambda e: e["date"], reverse=True)[:limit]:
        out.append(e | {"image_url": f"/v1/whats-new/{e['image']}" if e.get("image") else None,
                        "reports": [r for r in (_report(i) for i in e.get("reports", [])) if r]})
    return {"latest": out[0]["id"] if out else None, "entries": out}


def add(title: str, points: list[str], *, entry_id: str | None = None, when: date | None = None,
        image: str | None = None, report_ids: list[str] | None = None) -> dict:
    """Add an entry. ``image`` is a file already in ``whatsnew/``."""
    if image and (not IMAGE.match(image) or not (DIR / image).exists()):
        raise WhatsNewError(f"put the image in {DIR} first (lowercase name, .jpg or .png)")
    when = when or date.today()
    slug = entry_id or f"{when.isoformat()}-{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:40]}"
    entries = _read()
    if any(e["id"] == slug for e in entries):
        raise WhatsNewError(f"entry {slug} already exists")
    entry = {"id": slug, "date": when.isoformat(), "title": title, "points": points}
    if image:
        entry["image"] = image
    if report_ids:
        entry["reports"] = report_ids
    DIR.mkdir(exist_ok=True)
    ENTRIES.write_text(json.dumps({"entries": [entry, *entries]}, indent=2, ensure_ascii=False) + "\n")
    return entry


def image(name: str) -> Path:
    path = DIR / name
    if not IMAGE.match(name) or not path.exists():
        raise WhatsNewError("No such image.")
    return path
