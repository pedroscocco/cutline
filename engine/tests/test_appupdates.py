"""Over-the-air updates for the standalone app, in the Expo Updates v1 protocol."""

import json

import pytest
from fastapi.testclient import TestClient

from cutline import api, appupdates

RT = "abc123"


def _publish(root, name, uid, platform="android"):
    d = root / RT / name
    (d / "dist" / "_expo" / "static" / "js" / "android").mkdir(parents=True)
    (d / "dist" / "assets").mkdir()
    (d / "dist" / "_expo" / "static" / "js" / "android" / "index.hbc").write_bytes(b"bundle " + name.encode())
    (d / "dist" / "assets" / "f00d").write_bytes(b"png")
    (d / "dist" / "metadata.json").write_text(json.dumps({"fileMetadata": {platform: {
        "bundle": "_expo/static/js/android/index.hbc", "assets": [{"path": "assets/f00d", "ext": "png"}]}}}))
    (d / "update.json").write_text(json.dumps({"id": uid, "created_at": "2026-11-15T15:00:00Z", "runtime": RT,
                                               "platforms": [platform], "build": "f201208", "expo_client": {"name": "Cutline"}}))


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(appupdates, "ROOT", tmp_path)
    monkeypatch.setattr(appupdates, "APK", tmp_path / "cutline.apk")
    return tmp_path


HEADERS = {"expo-protocol-version": "1", "expo-platform": "android", "expo-runtime-version": RT,
           "x-forwarded-proto": "https", "x-forwarded-host": "mini.ts.net:8788"}


def _parts(r):
    boundary = r.headers["content-type"].split("boundary=")[1]
    out = {}
    for chunk in r.content.decode().split(f"--{boundary}")[1:-1]:
        head, body = chunk.split("\r\n\r\n", 1)
        out[head.split('name="')[1].split('"')[0]] = json.loads(body)
    return out


def test_newest_update_for_the_phones_runtime(root):
    _publish(root, "20261115T140000Z-a", "11111111-1111-4111-8111-111111111111")
    _publish(root, "20261115T150000Z-b", "22222222-2222-4222-8222-222222222222")
    r = TestClient(api.app).get("/v1/app-updates/manifest", headers=HEADERS)
    assert r.status_code == 200 and r.headers["expo-protocol-version"] == "1"
    m = _parts(r)["manifest"]
    assert m["id"].startswith("2222") and m["runtimeVersion"] == RT
    launch = m["launchAsset"]
    assert launch["url"] == f"https://mini.ts.net:8788/v1/app-updates/{RT}/20261115T150000Z-b/_expo/static/js/android/index.hbc"
    assert launch["contentType"] == "application/javascript" and "=" not in launch["hash"]
    assert m["assets"][0]["contentType"] == "image/png" and m["assets"][0]["fileExtension"] == ".png"
    asset = TestClient(api.app).get(launch["url"].removeprefix("https://mini.ts.net:8788"))
    assert asset.content == b"bundle 20261115T150000Z-b"


def test_no_update_when_the_phone_has_it_or_none_is_published(root):
    client = TestClient(api.app)
    assert client.get("/v1/app-updates/manifest", headers=HEADERS).status_code == 204
    _publish(root, "20261115T150000Z-b", "22222222-2222-4222-8222-222222222222")
    r = client.get("/v1/app-updates/manifest", headers=HEADERS | {"expo-current-update-id": "22222222-2222-4222-8222-222222222222"})
    assert _parts(r) == {"directive": {"type": "noUpdateAvailable"}}
    other = client.get("/v1/app-updates/manifest", headers=HEADERS | {"expo-runtime-version": "older"})
    assert other.status_code == 204


def test_assets_stay_inside_the_update(root):
    _publish(root, "20261115T150000Z-b", "22222222-2222-4222-8222-222222222222")
    with pytest.raises(appupdates.UpdateError):
        appupdates.asset_path(RT, "20261115T150000Z-b", "../update.json")
    with pytest.raises(appupdates.UpdateError):
        appupdates.asset_path("..", "x", "metadata.json")
    assert TestClient(api.app).get("/v1/app-updates/cutline.apk").status_code == 404
