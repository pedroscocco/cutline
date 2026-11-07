"""Plans in progress: start returns immediately, trains arrive as pairs answer."""

from __future__ import annotations

import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout, as_completed
from dataclasses import dataclass, field

from ..log import log
from ..model import BikeClass
from ..search import Planner, PlanRun, SearchParams
from ..serialize import facilities_for, option_brief

DEADLINE_S = 35
TTL_S = 900
_jobs: dict[str, "Job"] = {}
_guard = threading.Lock()


def _short(name: str) -> str:
    for tail in (" Rail Station", " Underground Station", " DLR Station"):
        name = name.removesuffix(tail)
    return name.removeprefix("London ")


@dataclass
class Job:
    id: str
    planner: Planner
    run: PlanRun
    request: dict
    created: float
    pending: dict = field(default_factory=dict)
    total: int = 0
    completed: int = 0
    timed_out: int = 0
    done: bool = False
    error: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


def _work(job: Job) -> None:
    pool = ThreadPoolExecutor(max_workers=job.planner.p.workers)
    futures = {pool.submit(job.planner.fetch_pair, job.run, p): p for p in job.run.chosen}
    try:
        for fut in as_completed(futures, timeout=DEADLINE_S):
            pair = futures[fut]
            journeys, estimated = fut.result()
            with job.lock:
                job.planner.ingest(job.run, pair, journeys, estimated)
                job.pending.pop(id(pair), None)
                job.completed += 1
            log.info("job %s pair %d/%d %s -> %s: %s", job.id, job.completed, job.total, _short(pair[2]["stop"].name),
                     _short(pair[4]["stop"].name), "failed" if journeys is None else f"{len(journeys)} journeys")
        job.planner.finish(job.run)
    except FuturesTimeout:
        with job.lock:
            job.timed_out = len(job.pending)
            job.pending.clear()
        log.warning("job %s hit the %ds deadline with %d pairs unanswered", job.id, DEADLINE_S, job.timed_out)
    except Exception as e:  # noqa: BLE001
        job.error = str(e)
        log.exception("job %s failed", job.id)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        job.done = True
        log.info("job %s done in %.1fs: %d options, %d blocked, %d timed out", job.id, time.monotonic() - job.created,
                 len(job.run.options), len(job.run.blocked), job.timed_out)


def start(o: dict, d: dict, when, preference: str, max_cycle_min, pace: float, bike: str) -> Job:
    now = time.monotonic()
    with _guard:
        for k in [k for k, j in _jobs.items() if now - j.created > TTL_S]:
            del _jobs[k]
    planner = Planner(SearchParams(preference=preference, max_total_cycle_min=max_cycle_min,
                                   cycle_time_factor=max(0.6, min(pace, 2.0))))
    run = planner.prepare((o["lat"], o["lon"]), (d["lat"], d["lon"]), when, BikeClass(bike))
    job = Job(secrets.token_hex(6), planner, run,
              {"origin": o, "destination": d, "when": when, "preference": preference,
               "max_cycle_min": max_cycle_min, "pace": pace, "bike": bike}, now)
    job.total = len(run.chosen)
    job.pending = {id(p): (_short(p[2]["stop"].name), _short(p[4]["stop"].name)) for p in run.chosen}
    with _guard:
        _jobs[job.id] = job
    log.info("job %s start %s -> %s pref=%s pairs=%d", job.id, o.get("label"), d.get("label"), preference, job.total)
    threading.Thread(target=_work, args=(job,), daemon=True).start()
    return job


def get(job_id: str) -> Job | None:
    with _guard:
        return _jobs.get(job_id)


def progress(job: Job) -> dict:
    return {"job_id": job.id, "done": job.done, "total": job.total, "completed": job.completed,
            "timed_out": job.timed_out, "error": job.error,
            "pending": [{"from": a, "to": b} for a, b in dict.fromkeys(job.pending.values())]}


def snapshot(job: Job):
    with job.lock:
        return job.planner.snapshot(job.run, final=job.done)


def app_view(job: Job) -> dict:
    from .journeys import app_payload
    r = snapshot(job)
    q = job.request
    fac = facilities_for(r.options[:5]) if job.done else {}
    return app_payload(r, q["origin"], q["destination"], q["when"], q["preference"], q["max_cycle_min"], q["pace"], q["bike"], fac) | {"progress": progress(job)}


def brief(job: Job) -> dict:
    r = snapshot(job)
    labels = (job.request["origin"].get("label", ""), job.request["destination"].get("label", ""))
    return {"progress": progress(job), "options": [option_brief(c, i + 1, labels=labels) for i, c in enumerate(r.options[:5])],
            "not_possible": [option_brief(c, labels=labels) for c in r.blocked[:3]],
            "earliest_legal_if_blocked": [option_brief(c, labels=labels) for c in r.later_legal]}
