"""Reports filed from inside the app, for people and agents to triage."""
from datetime import datetime
from typing import Annotated
from uuid import uuid4

from pydantic import Field

from .. import reports as store
from .common import ResolveError
from .registry import op


def _safely(fn, *args):
    try:
        return fn(*args)
    except store.ReportError as e:
        raise ResolveError(str(e)) from e


@op("system", title="File an in-app report", tags=["write"])
def submit_report(
    note: Annotated[str, Field(max_length=2000, description="What's wrong or wanted, in the rider's words.")] = "",
    kind: Annotated[store.Kind, Field(description="looks_wrong, bug, remove, add or other.")] = "other",
    screen: Annotated[str, Field(max_length=40, description="The app screen the report is about.")] = "unknown",
    occurred_at: Annotated[datetime | None, Field(description="When it was captured. Omit for now.")] = None,
    report_id: Annotated[str | None, Field(pattern=store.ID, description="Client id, so retries don't file twice.")] = None,
    session: Annotated[str | None, Field(max_length=80, pattern=r"^[a-zA-Z0-9_-]+$", description="Diagnostics session to join logs on.")] = None,
    build: Annotated[str | None, Field(max_length=80)] = None,
    actions: Annotated[list[store.Action], Field(max_length=200, description="Recent steps, oldest first.")] = [],  # noqa: B006
    screenshot: Annotated[str | None, Field(description="The screen as base64 JPEG.")] = None,
    marked: Annotated[str | None, Field(description="The screenshot with the rider's drawing, as base64 JPEG.")] = None,
) -> dict:
    """Save a report with its screenshot, markup and recent actions. Retained locally, up to 300 reports."""
    when = occurred_at or datetime.now().astimezone()
    return _safely(store.submit, report_id or f"r-{uuid4().hex[:16]}", when, kind, note, screen, session, build, actions, screenshot, marked)


@op("system", title="List in-app reports")
def list_reports(status: Annotated[store.Status | None, Field(description="Only reports in this state.")] = None,
                 limit: Annotated[int, Field(ge=1, le=300)] = 50) -> dict:
    """List reports, newest first. Use get_report for the full evidence of one."""
    return store.listing(status, limit)


@op("system", title="Read one report with its evidence")
def get_report(report_id: Annotated[str, Field(pattern=store.ID)]) -> dict:
    """A report with image paths and URLs, its action log, and the diagnostics and server logs from around it."""
    return _safely(store.detail, report_id)


@op("system", title="Update a report", tags=["write"])
def update_report(report_id: Annotated[str, Field(pattern=store.ID)],
                  status: store.Status,
                  resolution: Annotated[str | None, Field(max_length=2000, description="What was done about it.")] = None) -> dict:
    """Move a report through new, in_progress, done or wont_fix, with a note on what was done."""
    return _safely(store.update, report_id, status, resolution)


# ------------------------------------------------------------------ what's new
from .. import whatsnew  # noqa: E402


@op("system", title="What's new in Cutline")
def whats_new(limit: Annotated[int, Field(ge=1, le=50)] = 20) -> dict:
    """Notes on recent changes, newest first, each with the in-app reports it resolves
    (what the rider wrote and its status). ``latest`` is the newest entry's id: the app
    shows it once when the id is new on the phone."""
    return whatsnew.listing(limit)


@op("system", title="Add a What's new entry", tags=["write"])
def add_whats_new(
    title: Annotated[str, Field(min_length=3, max_length=80, description="Short, in the rider's terms.")],
    points: Annotated[list[Annotated[str, Field(max_length=200)]], Field(min_length=1, max_length=5,
                      description="One to five short bullet points.")],
    report_ids: Annotated[list[Annotated[str, Field(pattern=store.ID)]] | None,
                          Field(description="In-app reports this change resolves.")] = None,
    image: Annotated[str | None, Field(description="An image file already in engine/whatsnew/.")] = None,
    date: Annotated[str | None, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Release date; default today.")] = None,
) -> dict:
    """Record a change the rider can see. Add one after every user-visible change,
    naming the reports it fixes."""
    from datetime import date as _date
    try:
        return whatsnew.add(title, points, image=image, report_ids=report_ids,
                            when=_date.fromisoformat(date) if date else None)
    except whatsnew.WhatsNewError as e:
        raise ResolveError(str(e)) from e
