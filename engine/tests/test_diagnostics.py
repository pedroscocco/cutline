import importlib
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from cutline import diagnostics as d
from cutline.ops import call_op


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(d, "STORE", tmp_path / "events.sqlite3")


def test_retry_cursor_privacy_and_summary():
    payload = {"id": "phone-1", "kind": "request", "request_id": "req-1", "route": "/v1/plan",
               "duration_ms": 1250, "status": 502, "outcome": "http_error", "note": "secret location"}
    call_op("record_diagnostics", {"events": [payload, payload]})
    page = call_op("diagnostic_events")
    assert len(page["events"]) == 1 and "note" not in page["events"][0]
    assert call_op("diagnostic_events", {"after": page["next_cursor"]})["events"] == []
    summary = call_op("diagnostic_summary")
    assert summary["errors"] == 1 and summary["timings"][0]["p95_ms"] == 1250
    with pytest.raises(ValidationError):
        call_op("record_diagnostics", {"events": [payload | {"route": "/v1/places?q=home"}]})


def test_concurrent_writes_bounded_retention(monkeypatch):
    monkeypatch.setattr(d, "MAX_EVENTS", 5)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda i: d.record([d.Event(id=f"e-{i}", kind="js_stall")]), range(20)))
    assert len(d.read()["events"]) == 5
    assert d.read(1)["cursor_expired"]
    with d._connect() as db:
        db.execute("UPDATE events SET received_at='2000-01-01T00:00:00+00:00'")
    d.record([])
    assert not d.read()["events"]


def test_feedback_and_request_correlation():
    call_op("report_feedback", {"note": "Search spinner stayed visible", "session": "phone-1"})
    api = importlib.import_module("cutline.api")
    client = TestClient(api.app)
    response = client.post("/v1/ops/list_bike_rules", json={}, headers={"x-cutline-request-id": "phone-request"})
    assert response.status_code == 200
    assert response.headers["x-cutline-request-id"] == "phone-request"
    events = d.read()["events"]
    assert events[0]["note"] == "Search spinner stayed visible"
    assert events[1]["request_id"] == "phone-request" and events[1]["route"] == "/v1/ops/{name}"


def test_store_failure_cannot_break_request(monkeypatch):
    def fail(*args):
        raise OSError("disk unavailable")
    monkeypatch.setattr(d, "record", fail)
    api = importlib.import_module("cutline.api")
    client = TestClient(api.app)
    assert client.post("/v1/ops/list_bike_rules", json={}).status_code == 200


def test_provider_warnings_are_indexed_without_sensitive_messages():
    from cutline.log import log
    log.warning("provider failed for private-address with key=SECRET")
    event = d.read()["events"][0]
    assert event["kind"] == "server_error" and event["level"] == "warning"
    assert "SECRET" not in str(event) and "private-address" not in str(event)
    assert event["line"] > 0
