import base64
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from cutline import diagnostics, reports
from cutline.calendar import LONDON
from cutline.ops import call_op
from cutline.ops.common import ResolveError

JPEG = base64.b64encode(b"\xff\xd8\xff\xe0 pretend picture").decode()
WHEN = datetime(2026, 11, 7, 14, 30, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(reports, "STORE", tmp_path / "reports")
    monkeypatch.setattr(reports, "SERVER_LOG", tmp_path / "api.log")
    monkeypatch.setattr(diagnostics, "STORE", tmp_path / "events.sqlite3")


def file(**over):
    args = {"report_id": "r-1", "occurred_at": WHEN.isoformat(), "note": "This dot jumps", "kind": "looks_wrong", "screen": "results",
            "session": "phone-1", "screenshot": JPEG, "marked": JPEG,
            "actions": [{"at": (WHEN - timedelta(seconds=9)).isoformat(), "kind": "request", "detail": "/v1/plan/start 200", "request_id": "req-9"}]}
    return call_op("submit_report", args | over)


def test_report_keeps_its_images_and_is_listed():
    assert file() == {"id": "r-1", "status": "new", "duplicate": False}
    full = call_op("get_report", {"report_id": "r-1"})
    assert full["note"] == "This dot jumps" and full["images"] == ["marked", "screen"]
    assert open(full["image_files"]["marked"]["path"], "rb").read().startswith(b"\xff\xd8\xff")
    listed = call_op("list_reports")
    assert listed["total"] == 1 and listed["reports"][0]["actions"] == 1 and "image_files" not in listed["reports"][0]


def test_a_retry_does_not_file_twice():
    file()
    assert file(note="Second try")["duplicate"] is True
    assert call_op("get_report", {"report_id": "r-1"})["note"] == "This dot jumps"
    assert call_op("list_reports")["total"] == 1


def test_a_bad_image_leaves_no_half_report():
    with pytest.raises(ResolveError):
        file(screenshot=base64.b64encode(b"<svg>not a jpeg</svg>").decode())
    with pytest.raises(ResolveError):
        file(marked="not base64!")
    assert call_op("list_reports")["total"] == 0


def test_ids_cannot_escape_the_store():
    with pytest.raises(ValidationError):
        call_op("get_report", {"report_id": "../../secrets"})
    with pytest.raises(reports.ReportError):
        reports.image("..", "screen")
    file()
    with pytest.raises(reports.ReportError):
        reports.image("r-1", "report")


def test_report_joins_the_session_requests_and_server_log():
    near = (WHEN - timedelta(seconds=20)).isoformat()
    far = (WHEN - timedelta(hours=3)).isoformat()
    diagnostics.record([
        diagnostics.Event(id="mine", kind="js_stall", session="phone-1", occurred_at=near),
        diagnostics.Event(id="engine", kind="request", source="engine", request_id="req-9", occurred_at=near),
        diagnostics.Event(id="old", kind="js_stall", session="phone-1", occurred_at=far),
        diagnostics.Event(id="other", kind="js_stall", session="phone-2", occurred_at=near),
    ])
    local = (WHEN - timedelta(seconds=5)).astimezone(LONDON).strftime("%H:%M:%S")
    reports.SERVER_LOG.write_text(f"01:00:00 INFO too early\n{local} INFO job abc done\nINFO: untimed access line\n")
    file()
    full = call_op("get_report", {"report_id": "r-1"})
    assert {e["id"] for e in full["diagnostics"]} == {"mine", "engine"}
    assert full["server_log"] == [f"{local} INFO job abc done"]


def test_one_odd_event_cannot_stop_a_report_opening(monkeypatch):
    near = (WHEN - timedelta(seconds=20)).isoformat()
    monkeypatch.setattr(diagnostics, "read", lambda *a: {"events": [
        {"id": "received-only", "session": "phone-1", "received_at": near},
        {"id": "unreadable", "session": "phone-1", "occurred_at": "yesterday"},
        {"id": "empty", "session": "phone-1"},
    ]})
    file()
    assert [e["id"] for e in call_op("get_report", {"report_id": "r-1"})["diagnostics"]] == ["received-only"]


def test_status_moves_and_filters():
    file()
    assert call_op("update_report", {"report_id": "r-1", "status": "done", "resolution": "Fixed in abc123"})["resolution"] == "Fixed in abc123"
    assert call_op("list_reports", {"status": "new"})["total"] == 0
    assert call_op("list_reports", {"status": "done"})["total"] == 1


def test_store_stays_bounded_and_keeps_open_reports(monkeypatch):
    monkeypatch.setattr(reports, "MAX_REPORTS", 2)
    file(report_id="closed", occurred_at=(WHEN + timedelta(hours=1)).isoformat())
    call_op("update_report", {"report_id": "closed", "status": "done"})
    file(report_id="open-1")
    file(report_id="open-2", occurred_at=(WHEN + timedelta(hours=2)).isoformat())
    assert {r["id"] for r in call_op("list_reports")["reports"]} == {"open-1", "open-2"}


def test_images_are_served_and_unknown_ones_are_not():
    from cutline.api import app
    file()
    client = TestClient(app)
    assert client.get("/v1/reports/r-1/marked.jpg").headers["content-type"] == "image/jpeg"
    assert client.get("/v1/reports/r-1/report.jpg").status_code == 404
    assert client.get("/v1/reports/nope/screen.jpg").status_code == 404
