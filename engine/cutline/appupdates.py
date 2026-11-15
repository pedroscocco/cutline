"""Over-the-air updates for the standalone app, served from this machine (ADR 0011).

The app's ``expo-updates`` asks ``/v1/app-updates/manifest`` on launch. We answer with
the newest update published for the phone's runtime version, in the Expo Updates
protocol (v1, multipart manifest). A runtime version is a fingerprint of the app's
native code, so an update only reaches APKs that can run it; native changes need a
new APK (``app/scripts/build-apk.sh``).

Publishing exports the JavaScript bundle and assets (``expo export``) into
``.cache/app-updates/<runtime>/<update>/`` with an ``update.json`` describing it.
The newest APK is kept as ``.cache/app-updates/cutline.apk`` for the phone to download.
"""

from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / ".cache" / "app-updates"
APP = Path(__file__).resolve().parents[2] / "app"
APK = ROOT / "cutline.apk"
SAFE = re.compile(r"^[A-Za-z0-9._-]{1,120}$")
KEEP = 5  # updates kept per runtime version


class UpdateError(ValueError):
    pass


def _b64url_sha256(data: bytes) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()


def _updates(runtime: str) -> list[Path]:
    """Published updates for a runtime version, newest first."""
    if not SAFE.match(runtime):
        return []
    d = ROOT / runtime
    return sorted((p for p in d.iterdir() if (p / "update.json").exists()), reverse=True) if d.is_dir() else []


def latest(runtime: str, platform: str = "android") -> dict | None:
    for p in _updates(runtime):
        u = json.loads((p / "update.json").read_text())
        if platform in u["platforms"]:
            return u | {"dir": p}
    return None


def manifest(runtime: str, platform: str, base_url: str) -> dict | None:
    """The Expo Updates manifest for the newest update, or None if there is none."""
    u = latest(runtime, platform)
    if not u:
        return None
    d: Path = u["dir"]
    meta = json.loads((d / "dist" / "metadata.json").read_text())["fileMetadata"][platform]

    def asset(rel: str, ext: str | None, launch: bool = False) -> dict:
        data = (d / "dist" / rel).read_bytes()
        ctype = "application/javascript" if launch else (mimetypes.guess_type(f"x.{ext}")[0] or "application/octet-stream")
        return {"hash": _b64url_sha256(data), "key": hashlib.md5(data).hexdigest(),  # noqa: S324  protocol asks for md5
                "fileExtension": ".bundle" if launch else f".{ext}", "contentType": ctype,
                "url": f"{base_url}/v1/app-updates/{runtime}/{d.name}/{rel}"}

    return {
        "id": u["id"], "createdAt": u["created_at"], "runtimeVersion": runtime,
        "launchAsset": asset(meta["bundle"], None, launch=True),
        "assets": [asset(a["path"], a["ext"]) for a in meta["assets"]],
        "metadata": {"build": u.get("build")}, "extra": {"expoClient": u.get("expo_client", {})},
    }


def multipart(parts: dict[str, dict]) -> tuple[bytes, str]:
    boundary = f"cutline-{uuid.uuid4().hex}"
    out = []
    for name, body in parts.items():
        out.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n"
                   f"Content-Type: application/json; charset=utf-8\r\n\r\n{json.dumps(body)}\r\n")
    out.append(f"--{boundary}--\r\n")
    return "".join(out).encode(), f"multipart/mixed; boundary={boundary}"


def asset_path(runtime: str, update: str, rel: str) -> Path:
    if not SAFE.match(runtime) or not SAFE.match(update):
        raise UpdateError("No such update.")
    base = (ROOT / runtime / update / "dist").resolve()
    path = (base / rel).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise UpdateError("No such asset.")
    return path


def _run(args: list[str], **kw) -> str:
    env = os.environ | {"PATH": f"{Path.home()}/.local/bin:/opt/homebrew/bin:/usr/bin:/bin", "CI": "1"} | kw.pop("env", {})
    r = subprocess.run(args, cwd=APP, env=env, capture_output=True, text=True, timeout=900, check=False)  # noqa: S603
    if r.returncode:
        raise UpdateError(f"{' '.join(args[:3])} failed: {(r.stderr or r.stdout)[-600:]}")
    return r.stdout


def runtime_version(platform: str = "android") -> str:
    """The fingerprint the app's native code has now, as the APK built from it reports it."""
    out = _run(["node", "node_modules/expo-updates/bin/cli.js", "runtimeversion:resolve", "--platform", platform])
    return json.loads(out)["runtimeVersion"]


def build_id() -> str:
    head = _run(["git", "rev-parse", "--short", "HEAD"], env={"GIT_CONFIG_GLOBAL": "/dev/null"}).strip()
    dirty = _run(["git", "status", "--porcelain", "--", "."], env={"GIT_CONFIG_GLOBAL": "/dev/null"}).strip()
    return f"{head}-local" if dirty else head


def publish(message: str = "", platform: str = "android") -> dict:
    """Export the app's JavaScript and publish it for phones with the current runtime version."""
    runtime = runtime_version(platform)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    build = build_id()
    name = f"{now:%Y%m%dT%H%M%SZ}-{build}"
    d = ROOT / runtime / name
    d.mkdir(parents=True)
    try:
        env = {"EXPO_PUBLIC_BUILD_ID": build, "EXPO_PUBLIC_BUILT_AT": now.isoformat().replace("+00:00", "Z")}
        _run(["npx", "expo", "export", "--platform", platform, "--output-dir", str(d / "dist")], env=env)
        expo_client = json.loads(_run(["npx", "expo", "config", "--type", "public", "--json"]))
        update = {"id": str(uuid.uuid4()), "created_at": now.isoformat().replace("+00:00", "Z"), "runtime": runtime,
                  "platforms": [platform], "build": build, "message": message, "expo_client": expo_client}
        (d / "update.json").write_text(json.dumps(update, indent=2) + "\n")
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    for old in _updates(runtime)[KEEP:]:
        shutil.rmtree(old, ignore_errors=True)
    return {k: update[k] for k in ("id", "created_at", "runtime", "build", "message")}


def status() -> dict:
    runtimes = []
    if ROOT.is_dir():
        for r in sorted(p for p in ROOT.iterdir() if p.is_dir()):
            ups = [json.loads((p / "update.json").read_text()) for p in _updates(r.name)]
            runtimes.append({"runtime": r.name, "updates": [{k: u.get(k) for k in ("id", "created_at", "build", "message")} for u in ups]})
    apk = json.loads((ROOT / "apk.json").read_text()) if (ROOT / "apk.json").exists() and APK.exists() else None
    return {"runtimes": runtimes, "apk": apk}
