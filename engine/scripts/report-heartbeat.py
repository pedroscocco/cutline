#!/usr/bin/env python3
"""Ping the agent when the in-app reports inbox has something new.

launchd runs this every 5 minutes (scripts/install-heartbeat.sh). It only reads the
report folders, so a quiet check costs nothing. When a report is `new` and hasn't
been announced yet, it POSTs once to CUTLINE_REPORTS_WEBHOOK (a T3 Code scheduled
task bound to the working thread), which starts a turn to pick the reports up.
A report still `new` an hour after its ping is announced again, in case that run
failed. The webhook URL holds a token: keep it in engine/.env.local, never in git.

    scripts/report-heartbeat.py            # check, ping if needed
    scripts/report-heartbeat.py --dry-run  # say what it would do
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
STORE = Path(os.environ.get("CUTLINE_REPORTS_DIR", ENGINE / ".cache/reports"))
STATE = ENGINE / ".state/report-heartbeat.json"
AGAIN_AFTER = 3600


def setting(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    env = ENGINE / ".env.local"
    for line in env.read_text().splitlines() if env.exists() else []:
        key, _, value = line.partition("=")
        if key.strip() == name:
            return value.strip().strip("'\"")
    return None


def waiting() -> list[str]:
    ids = []
    for path in sorted(STORE.glob("*/report.json")):
        try:
            if json.loads(path.read_text()).get("status") == "new":
                ids.append(path.parent.name)
        except (OSError, ValueError):
            continue  # a report mid-write; the next beat sees it
    return ids


def log(message: str) -> None:
    print(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}", flush=True)


def main() -> int:
    dry = "--dry-run" in sys.argv
    now = time.time()
    new = waiting()
    sent = json.loads(STATE.read_text()).get("sent", {}) if STATE.exists() else {}
    sent = {i: t for i, t in sent.items() if i in new}  # forget handled reports
    due = [i for i in new if now - sent.get(i, 0) > AGAIN_AFTER]
    if not due:
        if dry:
            log(f"nothing to send ({len(new)} new, all announced)")
        return 0
    url = setting("CUTLINE_REPORTS_WEBHOOK")
    if not url:
        log("CUTLINE_REPORTS_WEBHOOK is not set; cannot announce " + ", ".join(due))
        return 1
    if dry:
        log(f"would announce {len(new)} new: {', '.join(new)}")
        return 0
    body = json.dumps({"event": "cutline.reports.new", "count": len(new), "ids": new}).encode()
    request = urllib.request.Request(url, body, {"Content-Type": "application/json", "User-Agent": "cutline-heartbeat"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status = response.status
    except Exception as e:  # noqa: BLE001 - any failure means try again next beat
        log(f"ping failed, will retry: {e}")
        return 1
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"sent": sent | {i: now for i in new}}, indent=1))
    log(f"announced {len(new)} new report(s) ({status}): {', '.join(new)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
