"""Access tokens and pairing codes for agents and remote clients.

Model
-----
* A **token** (``cut_…``) is a bearer credential with a name and scopes
  (``mcp``, ``api``). Only its SHA-256 hash is stored.
* A **pairing code** (``ABCD-EFGH-JKLM``) is short-lived and single-use. The
  owner creates it on the Mac (``cutline auth pair``) and hands the code or the
  pairing link to whoever sets up the agent. Redeeming it at ``POST /auth/pair``
  (or opening the link) returns a fresh token once.
* Failed redemptions are rate-limited per client address.

Storage: ``engine/.secrets/auth.json`` (gitignored, mode 600).
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

STORE = Path(os.environ.get("CUTLINE_AUTH_STORE", Path(__file__).resolve().parent.parent / ".secrets" / "auth.json"))
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I
SCOPES = ("mcp", "api")
_lock = threading.Lock()
_failures: dict[str, list[float]] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _h(secret: str) -> str:
    return hashlib.sha256(secret.strip().encode()).hexdigest()


def _load() -> dict:
    if STORE.exists():
        return json.loads(STORE.read_text())
    return {"tokens": [], "pairings": []}


def _save(data: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    os.chmod(tmp, 0o600)
    tmp.replace(STORE)


def _prune(data: dict) -> None:
    now = _now().isoformat()
    data["pairings"] = [p for p in data["pairings"] if p["expires"] > now]


def issue_token(name: str, scopes: tuple[str, ...] = SCOPES) -> tuple[str, str]:
    """Create a token. Returns (token_id, token); the token is shown only once."""
    token = "cut_" + secrets.token_urlsafe(32)
    tid = secrets.token_hex(4)
    with _lock:
        data = _load()
        data["tokens"].append({"id": tid, "name": name, "hash": _h(token), "scopes": list(scopes),
                               "created": _now().isoformat(timespec="seconds"), "last_used": None})
        _save(data)
    return tid, token


def create_pairing(name: str, ttl_min: int = 15, scopes: tuple[str, ...] = SCOPES) -> tuple[str, datetime]:
    code = "-".join("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3))
    expires = _now() + timedelta(minutes=ttl_min)
    with _lock:
        data = _load()
        _prune(data)
        data["pairings"].append({"hash": _h(code.upper()), "name": name, "scopes": list(scopes),
                                 "expires": expires.isoformat(timespec="seconds")})
        _save(data)
    return code, expires


def rate_limited(client: str, limit: int = 10, window_s: int = 600) -> bool:
    now = time.monotonic()
    hits = [t for t in _failures.get(client, []) if now - t < window_s]
    _failures[client] = hits
    return len(hits) >= limit


def redeem_pairing(code: str, client: str = "?", client_name: str | None = None) -> dict | None:
    """Exchange a pairing code for a new token (single use)."""
    if rate_limited(client):
        raise PermissionError("too many failed pairing attempts; wait 10 minutes")
    norm = code.strip().upper().replace(" ", "")
    if len(norm) == 12:
        norm = f"{norm[:4]}-{norm[4:8]}-{norm[8:]}"
    with _lock:
        data = _load()
        _prune(data)
        match = next((p for p in data["pairings"] if secrets.compare_digest(p["hash"], _h(norm))), None)
        if not match:
            _failures.setdefault(client, []).append(time.monotonic())
            _save(data)
            return None
        data["pairings"].remove(match)
        _save(data)
    name = match["name"] + (f" ({client_name})" if client_name else "")
    tid, token = issue_token(name, tuple(match["scopes"]))
    return {"token": token, "token_id": tid, "name": name, "scopes": match["scopes"]}


def verify(token: str | None, scope: str) -> dict | None:
    if not token:
        return None
    hv = _h(token)
    with _lock:
        data = _load()
        for t in data["tokens"]:
            if secrets.compare_digest(t["hash"], hv) and scope in t["scopes"]:
                last = t.get("last_used")
                if not last or (_now() - datetime.fromisoformat(last)).total_seconds() > 300:
                    t["last_used"] = _now().isoformat(timespec="seconds")
                    _save(data)
                return {"id": t["id"], "name": t["name"], "scopes": t["scopes"]}
    return None


def list_tokens() -> list[dict]:
    data = _load()
    _prune(data)
    return [{k: t[k] for k in ("id", "name", "scopes", "created", "last_used")} for t in data["tokens"]] + \
        [{"pending_pairing": p["name"], "expires": p["expires"]} for p in data["pairings"]]


def revoke(id_or_name: str) -> int:
    with _lock:
        data = _load()
        before = len(data["tokens"])
        hit = lambda t: id_or_name in (t["id"], t["name"]) or t["name"].startswith(id_or_name + " (")
        data["tokens"] = [t for t in data["tokens"] if not hit(t)]
        _save(data)
        return before - len(data["tokens"])
