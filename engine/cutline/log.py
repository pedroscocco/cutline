"""One logger for the engine. Lines go to stderr, which launchd writes to
.cache/logs/com.cutline.api.log, so `tail -f` shows what a request did."""

import logging
import sys

log = logging.getLogger("cutline")
if not log.handlers:
    h = logging.StreamHandler(sys.stderr)
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    log.addHandler(h)
    log.setLevel(logging.INFO)
    log.propagate = False


class _DiagnosticErrors(logging.Handler):
    """Index warnings/errors without copying potentially sensitive log messages."""
    def emit(self, record):
        from uuid import uuid4
        from .diagnostics import Event, best_effort
        try:
            best_effort(Event(id=uuid4().hex, kind="server_error", source="engine", outcome="error",
                              components=[record.module, record.funcName], line=record.lineno,
                              level="error" if record.levelno >= logging.ERROR else "warning"))
        except Exception:
            pass  # Never recurse into logging if the diagnostics store fails.


if not any(isinstance(handler, _DiagnosticErrors) for handler in log.handlers):
    log.addHandler(_DiagnosticErrors(logging.WARNING))
