"""Bounded, local diagnostics. Never store request bodies, queries or error messages."""
from __future__ import annotations

import json
import math
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

STORE = Path(os.environ.get("CUTLINE_DIAGNOSTICS_DB", Path(__file__).resolve().parents[1] / ".cache/diagnostics.sqlite3"))
MAX_EVENTS = 10000
RETENTION_DAYS = 14


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    build: str = Field(default="unknown", max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    kind: Literal["request", "render_error", "js_stall", "feedback", "server_error"]
    source: Literal["app", "engine"] = "app"
    session: str | None = Field(default=None, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    request_id: str | None = Field(default=None, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    route: str | None = Field(default=None, max_length=100, pattern=r"^[a-zA-Z0-9_/{}/-]+$")
    duration_ms: float | None = Field(default=None, ge=0, le=3600000, allow_inf_nan=False)
    status: int | None = Field(default=None, ge=0, le=599)
    outcome: Literal["ok", "http_error", "network_error", "timeout", "error"] = "ok"
    environment: Literal["development", "release", "unknown"] = "unknown"
    components: list[Annotated[str, Field(max_length=100, pattern=r"^[a-zA-Z0-9_.$<>-]+$")]] = Field(default_factory=list, max_length=20)
    line: int | None = Field(default=None, ge=0)
    level: Literal["warning", "error"] | None = None
    # Intentional user-authored feedback only; automatic events have no free text.
    note: str | None = Field(default=None, max_length=2000)


@contextmanager
def _connect():
    STORE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(STORE, timeout=3)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE, received_at TEXT, payload TEXT)")
        with db:
            yield db
    finally:
        db.close()


def record(events: list[Event]) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        for event in events:
            data = event.model_dump(exclude_none=True, mode="json")
            if event.kind != "feedback":
                data.pop("note", None)
            db.execute("INSERT OR IGNORE INTO events(id, received_at, payload) VALUES (?, ?, ?)",
                       (event.id, now, json.dumps(data)))
        db.execute("DELETE FROM events WHERE julianday(received_at) < julianday('now', ?)", (f"-{RETENTION_DAYS} days",))
        db.execute("DELETE FROM events WHERE seq IN (SELECT seq FROM events ORDER BY seq DESC LIMIT -1 OFFSET ?)", (MAX_EVENTS,))
    return {"accepted": len(events)}  # Includes already-received IDs; retry is safe.


def best_effort(event: Event) -> None:
    """Diagnostics must never turn a working request into a failed request."""
    try:
        record([event])
    except (OSError, sqlite3.Error):
        pass


def read(after: int = 0, limit: int = 100) -> dict:
    with _connect() as db:
        db.execute("DELETE FROM events WHERE julianday(received_at) < julianday('now', ?)", (f"-{RETENTION_DAYS} days",))
        rows = db.execute("SELECT seq, received_at, payload FROM events WHERE seq > ? ORDER BY seq LIMIT ?",
                          (after, limit)).fetchall()
        bounds = db.execute("SELECT min(seq), max(seq) FROM events").fetchone()
    return {"events": [{"seq": s, "received_at": t, **json.loads(p)} for s, t, p in rows],
            "next_cursor": rows[-1][0] if rows else after, "oldest_cursor": bounds[0],
            "latest_cursor": bounds[1], "retention_days": RETENTION_DAYS,
            "cursor_expired": bool(after and bounds[0] and after < bounds[0] - 1)}


def summary() -> dict:
    rows = read(0, MAX_EVENTS)["events"]
    groups: dict[str, list[float]] = {}
    for e in rows:
        if e["kind"] == "request" and "duration_ms" in e:
            key = f'{e["source"]}:{e["environment"]}:{e.get("route", "unknown")}'
            groups.setdefault(key, []).append(e["duration_ms"])
    timings = []
    for route, samples in sorted(groups.items()):
        samples.sort()
        timings.append({"group": route, "count": len(samples), "p50_ms": samples[(len(samples)-1)//2],
                        "p95_ms": samples[max(0, math.ceil(len(samples)*.95)-1)], "max_ms": samples[-1]})
    return {"retained_events": len(rows), "errors": sum(e["outcome"] != "ok" for e in rows),
            "js_stalls": sum(e["kind"] == "js_stall" for e in rows), "timings": timings,
            "retention_days": RETENTION_DAYS}
