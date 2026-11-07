"""Diagnostics shared by the phone, CLI and agents."""
from typing import Annotated
from uuid import uuid4

from pydantic import Field

from .. import diagnostics as store
from .registry import op


@op("system", title="Record diagnostic events", tags=["write"])
def record_diagnostics(events: Annotated[list[store.Event], Field(max_length=25)]) -> dict:
    """Accept a small retry-safe batch of structured phone diagnostics, without queries or locations."""
    return store.record(events)


@op("system", title="Read diagnostic events")
def diagnostic_events(after: Annotated[int, Field(ge=0)] = 0,
                      limit: Annotated[int, Field(ge=1, le=500)] = 100) -> dict:
    """Read events oldest-first after a durable sequence cursor. Save next_cursor after processing."""
    return store.read(after, limit)


@op("system", title="Summarize diagnostic timings")
def diagnostic_summary() -> dict:
    """Summarize retained errors and request p50/p95 by source, environment and route. Not FPS measurements."""
    return store.summary()


@op("system", title="Record rider feedback", tags=["write"])
def report_feedback(note: Annotated[str, Field(min_length=1, max_length=2000)],
                    session: Annotated[str | None, Field(max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")] = None) -> dict:
    """Save intentional rider feedback for agent triage. The note is retained locally for up to 14 days."""
    event = store.Event(id=uuid4().hex, kind="feedback", session=session, note=note)
    store.record([event])
    return {"id": event.id}
