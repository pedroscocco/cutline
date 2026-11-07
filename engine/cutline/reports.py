"""Reports filed from inside the app: a screenshot, what the rider marked on it, a
note, and the actions leading up to it.

Each report is a folder under .cache/reports/ holding report.json and its images, so
an agent on this machine can open them directly. Reports are intentional, so unlike
automatic diagnostics they may hold free text and pictures of the rider's screen.
They stay on this machine and are gitignored with the rest of .cache/.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from . import diagnostics
from .calendar import LONDON

ROOT = Path(__file__).resolve().parents[1]
STORE = Path(os.environ.get("CUTLINE_REPORTS_DIR", ROOT / ".cache/reports"))
SERVER_LOG = Path(os.environ.get("CUTLINE_SERVER_LOG", ROOT / ".cache/logs/com.cutline.api.log"))
MAX_REPORTS = 300
MAX_IMAGE_BYTES = 4_000_000
IMAGES = ("screen", "marked")
ID = r"^[a-zA-Z0-9_-]{1,80}$"
LOOK_BACK = timedelta(minutes=5)
LOOK_AHEAD = timedelta(seconds=30)
LOG_TAIL = 8000
LOG_LINES = 200

Kind = Literal["looks_wrong", "bug", "remove", "add", "other"]
Status = Literal["new", "in_progress", "done", "wont_fix"]


class Action(BaseModel):
    """One step the rider or the app took before the report."""
    model_config = ConfigDict(extra="forbid")
    at: datetime
    kind: str = Field(min_length=1, max_length=40, pattern=r"^[a-z_]+$")
    detail: str | None = Field(default=None, max_length=200)
    request_id: str | None = Field(default=None, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")


class ReportError(ValueError):
    """The report can't be stored or found; the message is safe to show."""


def _folder(report_id: str) -> Path:
    if not re.fullmatch(ID, report_id):
        raise ReportError("Not a report id.")
    return STORE / report_id


def _jpeg(encoded: str, name: str) -> bytes:
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as e:
        raise ReportError(f"{name} is not valid base64.") from e
    if len(raw) > MAX_IMAGE_BYTES:
        raise ReportError(f"{name} is too large.")
    if not raw.startswith(b"\xff\xd8\xff"):
        raise ReportError(f"{name} must be a JPEG.")
    return raw


def _write(path: Path, data: bytes) -> None:
    temp = path.with_suffix(f".{uuid4().hex}.tmp")
    temp.write_bytes(data)
    temp.replace(path)


def _load(report_id: str) -> dict:
    path = _folder(report_id) / "report.json"
    if not path.exists():
        raise ReportError(f"No report {report_id}.")
    return json.loads(path.read_text())


def _save(report: dict) -> None:
    _write(_folder(report["id"]) / "report.json", json.dumps(report, indent=1, default=str).encode())


def _trim() -> None:
    """Keep the store bounded, dropping finished reports first and then the oldest."""
    reports = _all()
    extra = len(reports) - MAX_REPORTS
    if extra <= 0:
        return
    closed = [r for r in reports if r["status"] in ("done", "wont_fix")]
    for r in (sorted(closed, key=_when) + sorted(reports, key=_when))[:extra]:
        shutil.rmtree(_folder(r["id"]), ignore_errors=True)


def _when(report: dict) -> str:
    return report["occurred_at"]


def _all() -> list[dict]:
    if not STORE.exists():
        return []
    out = []
    for folder in STORE.iterdir():
        try:
            out.append(json.loads((folder / "report.json").read_text()))
        except (OSError, ValueError):
            continue  # a half-written or foreign folder is not a report
    return out


def submit(report_id: str, occurred_at: datetime, kind: str, note: str, screen_name: str, session: str | None,
           build: str | None, actions: list[Action], screen: str | None, marked: str | None) -> dict:
    """Store a report. Retrying with the same id returns the first copy."""
    folder = _folder(report_id)
    if (folder / "report.json").exists():
        return {"id": report_id, "status": _load(report_id)["status"], "duplicate": True}
    # Validate both before writing anything, so a bad image can't leave half a report.
    images = {name: _jpeg(data, name) for name, data in (("screen", screen), ("marked", marked)) if data}
    folder.mkdir(parents=True, exist_ok=True)
    for name, raw in images.items():
        _write(folder / f"{name}.jpg", raw)
    _save({"id": report_id, "occurred_at": occurred_at.astimezone(timezone.utc).isoformat(), "status": "new", "kind": kind,
           "note": note, "screen": screen_name, "session": session, "build": build, "images": sorted(images),
           "actions": [a.model_dump(mode="json") for a in actions], "resolution": None})
    _trim()
    return {"id": report_id, "status": "new", "duplicate": False}


def _summary(report: dict) -> dict:
    return {k: report[k] for k in ("id", "occurred_at", "status", "kind", "note", "screen", "images", "resolution")} | {
        "actions": len(report["actions"])}


def listing(status: str | None, limit: int) -> dict:
    reports = sorted(_all(), key=_when, reverse=True)
    if status:
        reports = [r for r in reports if r["status"] == status]
    return {"reports": [_summary(r) for r in reports[:limit]], "total": len(reports)}


def _window(report: dict) -> tuple[datetime, datetime]:
    when = datetime.fromisoformat(report["occurred_at"])
    first = min([when - LOOK_BACK, *(datetime.fromisoformat(a["at"]) for a in report["actions"])])
    return max(first, when - timedelta(minutes=30)), when + LOOK_AHEAD


def _event_time(event: dict) -> datetime | None:
    """When an event happened. Older events only have the time they were received."""
    raw = event.get("occurred_at") or event.get("received_at")
    try:
        at = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def _events(report: dict, start: datetime, end: datetime) -> list[dict]:
    """Diagnostics from this phone session, plus the engine's side of its requests."""
    ids = {a["request_id"] for a in report["actions"] if a.get("request_id")}
    out = []
    for e in diagnostics.read(0, diagnostics.MAX_EVENTS)["events"]:
        at = _event_time(e)
        mine = at is not None and ((report["session"] and e.get("session") == report["session"]) or e.get("request_id") in ids)
        if mine and start <= at <= end:
            out.append(e)
    return out


def _server_log(start: datetime, end: datetime) -> list[str]:
    """Timestamped engine log lines from the window. They carry only a local time."""
    if not SERVER_LOG.exists():
        return []
    lo, hi = start.astimezone(LONDON).strftime("%H:%M:%S"), end.astimezone(LONDON).strftime("%H:%M:%S")
    with SERVER_LOG.open(errors="replace") as f:
        lines = f.readlines()[-LOG_TAIL:]
    hits = [ln.rstrip() for ln in lines if re.match(r"\d\d:\d\d:\d\d ", ln) and (lo <= ln[:8] <= hi if lo <= hi else (ln[:8] >= lo or ln[:8] <= hi))]
    return hits[-LOG_LINES:]


def detail(report_id: str) -> dict:
    """A full report, joined to the diagnostics and server logs from around it."""
    report = _load(report_id)
    folder = _folder(report_id)
    start, end = _window(report)
    images = {name: {"path": str(folder / f"{name}.jpg"), "url": f"/v1/reports/{report_id}/{name}.jpg"} for name in report["images"]}
    return report | {"image_files": images, "window": {"from": start.isoformat(), "to": end.isoformat()},
                     "diagnostics": _events(report, start, end), "server_log": _server_log(start, end)}


def update(report_id: str, status: str, resolution: str | None) -> dict:
    report = _load(report_id)
    report["status"] = status
    if resolution is not None:
        report["resolution"] = resolution
    _save(report)
    return _summary(report)


def image(report_id: str, name: str) -> Path:
    path = _folder(report_id) / f"{name}.jpg"
    if name not in IMAGES or not path.exists():
        raise ReportError("No such image.")
    return path

