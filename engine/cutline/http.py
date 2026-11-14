"""Tiny cached HTTP GET so scenario runs are reproducible and polite.

Responses are stored under spike/.cache/http keyed by URL. The retrieval time
is stored with the body so provenance survives cache hits.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .log import log

CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache" / "http"
USER_AGENT = "cutline-spike/0.1 (research prototype)"
_last_call = 0.0


def _redact(url: str) -> str:
    """Never write credentials into cache metadata or reports."""
    parts = urllib.parse.urlsplit(url)
    q = [(k, "REDACTED" if k.lower() in {"app_key", "key", "api_key"} else v)
         for k, v in urllib.parse.parse_qsl(parts.query)]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(q)))


def _scrub(text: str) -> str:
    """Remove credentials that APIs echo back (TfL embeds app_key in URIs)."""
    for var in ("TFL_APP_KEY", "RDM_LDB_KEY", "RDM_KB_STATIONS_KEY"):
        if (v := os.environ.get(var)):
            text = text.replace(v, "REDACTED")
    return text


def get_json(url: str, *, offline: bool = False, min_interval_s: float = 0.1,
             max_age_s: float | None = None, timeout: float = 20,
             headers: dict[str, str] | None = None) -> tuple[object, dict]:
    """Return (json_body, meta) where meta has url (redacted) and retrieved_at.

    ``max_age_s`` bounds how stale a cached response may be (None = forever,
    which suits frozen scenario runs; live planning passes a short age).
    """
    global _last_call
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(_redact(url).encode()).hexdigest()[:24]
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        cached = json.loads(path.read_text())
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(cached["meta"]["retrieved_at"])).total_seconds()
        if max_age_s is None or age <= max_age_s or offline or os.environ.get("CUTLINE_OFFLINE") == "1":
            return cached["body"], cached["meta"]
    if offline or os.environ.get("CUTLINE_OFFLINE") == "1":
        raise RuntimeError(f"offline and not cached: {_redact(url)}")

    wait = min_interval_s - (time.monotonic() - _last_call)
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})})
    started = time.monotonic()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(_scrub(resp.read().decode()))
            break
        except urllib.error.HTTPError as e:
            if e.code == 300:  # TfL returns disambiguation results as 300 Multiple Choices
                body = json.loads(_scrub(e.read().decode()))
                break
            if (e.code == 429 and attempt < 3) or (e.code >= 500 and attempt < 1):
                time.sleep(2 ** attempt * 2)
                continue
            body = {"_http_error": e.code, "_body": e.read().decode(errors="replace")[:2000]}
            log.warning("http %s from %s", e.code, _redact(url)[:120])
            if e.code >= 500:  # transient/unavailable: report, never cache
                return body, {"url": _redact(url), "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            break
        except (urllib.error.URLError, TimeoutError) as e:
            log.warning("http failed after %.1fs: %s (%s)", time.monotonic() - started, _redact(url)[:120], e)
            return {"_http_error": 0, "_body": str(e)}, {"url": _redact(url), "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    _last_call = time.monotonic()
    if _last_call - started > 5:
        log.info("http slow %.1fs: %s", _last_call - started, _redact(url)[:120])
    meta = {"url": _redact(url), "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    path.write_text(json.dumps({"meta": meta, "body": body}))
    return body, meta
