"""Registry, auth and access-policy tests (offline)."""

import asyncio
import importlib

import pytest

from cutline import auth
from cutline.ops import OPS, call_op, list_ops

EXPECTED = {"plan_journeys", "best_journey", "compare_preferences", "search_places", "find_stations_near",
            "cycle_route", "train_options", "station_info", "check_bike_rule", "list_bike_rules",
            "line_status", "service_info", "bike_windows", "start_journey_plan", "journey_plan_progress", "resolve_place"}


def test_every_capability_is_registered_with_a_described_schema():
    assert EXPECTED <= set(OPS)
    for o in list_ops():
        assert o.description, o.name
        props = o.schema().get("properties", {})
        for name, prop in props.items():
            if name in ("limit",):
                continue
            assert prop.get("description") or prop.get("anyOf") or prop.get("enum") or prop.get("type"), (o.name, name)
    assert [o.name for o in list_ops()][:3] == ["best_journey", "plan_journeys", "search_places"]  # primary first


def test_op_validation_rejects_bad_args():
    with pytest.raises(Exception):
        call_op("plan_journeys", {"origin": "x"})  # missing destination
    with pytest.raises(Exception):
        call_op("plan_journeys", {"origin": "a", "destination": "b", "preference": "scenic"})


def test_list_bike_rules_is_pure_data():
    r = call_op("list_bike_rules", {"line": "thameslink"})
    assert r["count"] >= 3 and all(x["source"] for x in r["rules"])


def test_bike_windows_weekday_weekend_and_status():
    wk = call_op("bike_windows", {"date": "2026-11-04", "at": "08:15"})
    assert [w["from"] for w in wk["no_bikes"]] == ["07:30", "16:00"]
    assert wk["status"] == "not_allowed" and wk["allowed_again_at"] == "09:30"
    mid = call_op("bike_windows", {"date": "2026-11-04", "at": "11:02"})
    assert mid["status"] == "allowed" and mid["allowed_until"] == "16:00"
    late = call_op("bike_windows", {"date": "2026-11-04", "at": "21:40"})
    assert late["status"] == "allowed" and late["allowed_until"] is None
    sat = call_op("bike_windows", {"date": "2026-11-07", "at": "08:15"})
    assert sat["no_bikes"] == [] and sat["status"] == "allowed" and sat["day_type"] == "weekend"
    hol = call_op("bike_windows", {"date": "2026-12-28", "at": "08:15"})
    assert hol["no_bikes"] == [] and hol["day_type"] == "public holiday"
    assert call_op("bike_windows", {"mode": "national-rail", "line": "thameslink", "date": "2026-11-04"})["conditional"]


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "STORE", tmp_path / "auth.json")
    auth._failures.clear()
    return tmp_path


def test_pairing_is_single_use_and_tokens_are_hashed(store):
    code, _ = auth.create_pairing("bot", ttl_min=5)
    res = auth.redeem_pairing(code, "1.1.1.1")
    assert res and res["token"].startswith("cut_")
    assert auth.redeem_pairing(code, "1.1.1.1") is None
    assert res["token"] not in (store / "auth.json").read_text()
    assert auth.verify(res["token"], "mcp")["name"] == "bot"
    assert auth.verify("cut_wrong", "mcp") is None


def test_scopes_and_revoke(store):
    _, tok = auth.issue_token("reader", ("api",))
    assert auth.verify(tok, "api") and not auth.verify(tok, "mcp")
    assert auth.revoke("reader") == 1 and not auth.verify(tok, "api")


def test_pairing_brute_force_is_rate_limited(store):
    for _ in range(10):
        assert auth.redeem_pairing("AAAA-BBBB-CCCC", "6.6.6.6") is None
    with pytest.raises(PermissionError):
        auth.redeem_pairing("AAAA-BBBB-CCCC", "6.6.6.6")


def test_http_access_policy(store):
    from fastapi.testclient import TestClient
    api = importlib.import_module("cutline.api")
    with TestClient(api.app) as c:
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        hdr = {"accept": "application/json, text/event-stream"}
        assert c.post("/mcp", json=body, headers=hdr).status_code == 401
        # Direct tailnet/LAN call to /v1 is open (the mobile app); proxied-without-identity is not.
        assert c.post("/v1/ops/list_bike_rules", json={}).status_code == 200
        assert c.post("/v1/ops/list_bike_rules", json={}, headers={"x-forwarded-for": "8.8.8.8"}).status_code == 401
        code, _ = auth.create_pairing("t", 5)
        tok = c.post("/auth/pair", json={"code": code}).json()["token"]
        auth_hdr = {"authorization": f"Bearer {tok}"}
        assert c.post("/v1/ops/list_bike_rules", json={}, headers={"x-forwarded-for": "8.8.8.8", **auth_hdr}).status_code == 200
        r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
            headers={**hdr, **auth_hdr})
        assert r.status_code == 200


def test_mcp_server_exposes_every_op_as_a_tool():
    from cutline.mcp_server import build_server
    tools = asyncio.run(build_server().list_tools())
    assert {t.name for t in tools} == set(OPS)
    assert all(t.annotations and t.annotations.read_only_hint == ("write" not in OPS[t.name].tags) for t in tools)
