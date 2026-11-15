"""HTTP server: the app API, the generic ops API, pairing, and MCP.

    uv run uvicorn cutline.api:app --host 0.0.0.0 --port 8787

Routes
    GET  /v1/health                 liveness + versions
    GET  /v1/places?q=              place search (app)
    POST /v1/plan                   full plan, blocking
    POST /v1/plan/start             cycle-only now, then poll the job for trains
    GET  /v1/plan/job/{id}          plan so far, with progress
    GET  /v1/places/resolve         coordinates for a place_id
    GET  /v1/reports/{id}/{name}.jpg  a report's screenshot (screen or marked)
    GET  /v1/whats-new/{name}       an image for a What's new entry
    GET  /v1/app-updates/manifest   over-the-air update for the standalone app (Expo Updates v1)
    GET  /v1/app-updates/cutline.apk  the newest standalone APK, to install on a phone
    GET  /v1/ops                    every capability with its JSON schema
    POST /v1/ops/{name}             call any capability with a JSON body
    POST /auth/pair                 {"code": "...", "client_name": "..."} -> token (single use)
    GET  /pair?code=...             same, as a page for humans (pairing link)
    POST /mcp                       MCP streamable HTTP (bearer token, scope "mcp")

Access policy
    /mcp always needs a token. /v1 is open to direct connections (localhost,
    LAN, tailnet: the mobile app) but needs a token for requests that come
    through a proxy without a tailnet identity (Tailscale Funnel), or for
    everyone when CUTLINE_API_AUTH=required.
"""

from __future__ import annotations

import contextlib
import html
import json
import os
import time
import re
from uuid import uuid4
from datetime import datetime
from typing import Literal

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field, ValidationError

from . import auth, diagnostics, reports
from .calendar import LONDON
from .mcp_server import build_server
from .adapters import places
from .log import log
from .ops import OPS, call_op, jobs, list_ops
from .ops.common import COVERAGE, ResolveError
from .ops.journeys import plan_for_app

PUBLIC_URL = os.environ.get("CUTLINE_PUBLIC_URL", "http://100.99.26.117:8787").rstrip("/")
OPEN_PATHS = ("/v1/health", "/auth/pair", "/pair")

mcp_server = build_server()
mcp_app = mcp_server.streamable_http_app(
    streamable_http_path="/mcp", stateless_http=True, json_response=True,
    # Host-header checks are replaced by bearer auth (Funnel/tailnet hostnames vary).
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI):
    import threading
    from . import timetable
    # Load the local timetable and today's trains before the first plan asks for them.
    threading.Thread(target=timetable.warm, name="timetable-warm", daemon=True).start()
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(title="Cutline", version="0.3.0", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ------------------------------------------------------------------ access
def _token(request: Request) -> str | None:
    h = request.headers.get("authorization", "")
    if h.lower().startswith("bearer "):
        return h[7:].strip()
    return request.headers.get("x-cutline-token")


def _client(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0].strip()


def _public(request: Request) -> bool:
    """Proxied without a tailnet identity = arrived from the internet (e.g. Tailscale Funnel)."""
    proxied = "x-forwarded-for" in request.headers or "forwarded" in request.headers
    return proxied and "tailscale-user-login" not in request.headers


@app.middleware("http")
async def request_log(request: Request, call_next):
    started = time.monotonic()
    supplied = request.headers.get("x-cutline-request-id", "")
    request_id = supplied if re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", supplied) else uuid4().hex
    status = 500
    # Route templates avoid storing searches, coordinates, job IDs or pairing codes.
    route = "/unknown"
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["x-cutline-request-id"] = request_id
        return response
    except Exception:
        log.exception("request %s crashed", request_id)
        raise
    finally:
        ms = (time.monotonic() - started) * 1000
        matched = request.scope.get("route")
        if matched is not None:
            route = re.sub(r":\w+}", "}", matched.path)  # {rel:path} -> {rel}
        is_diagnostics = request.url.path.startswith("/v1/ops/diagnostic") or request.url.path in (
            "/v1/ops/record_diagnostics", "/v1/ops/report_feedback")
        if request.url.path.startswith("/v1/") and not is_diagnostics:
            event = diagnostics.Event(id=uuid4().hex, kind="request", source="engine",
                request_id=request_id, route=route, status=status, duration_ms=min(ms, 3600000),
                outcome="http_error" if status >= 400 else "ok")
            await anyio.to_thread.run_sync(diagnostics.best_effort, event)
        if status >= 400 or ms > 1500:
            log.info("request %s %s status=%d %.0fms", request_id, route, status, ms)


@app.middleware("http")
async def access_control(request: Request, call_next):
    path = request.url.path
    if request.method == "OPTIONS" or any(path == p or path.startswith(p + "/") for p in OPEN_PATHS):
        return await call_next(request)
    if path.startswith("/mcp"):
        scope = "mcp"
    elif os.environ.get("CUTLINE_API_AUTH") == "required" or _public(request):
        scope = "api"
    else:
        return await call_next(request)
    who = await anyio.to_thread.run_sync(auth.verify, _token(request), scope)
    if not who:
        return JSONResponse({"error": "unauthorized",
                             "hint": "Send 'Authorization: Bearer <token>'. Get a token by redeeming a pairing code "
                                     "at POST /auth/pair (ask the server owner to run `cutline auth pair`)."},
                            status_code=401, headers={"WWW-Authenticate": 'Bearer realm="cutline"'})
    request.state.client = who
    return await call_next(request)


# -------------------------------------------------------------- app routes
class Point(BaseModel):
    lat: float
    lon: float
    label: str | None = None


class PlanRequest(BaseModel):
    origin: Point = Field(alias="from")
    destination: Point = Field(alias="to")
    depart_at: datetime | None = None
    preference: Literal["balanced", "least_cycling", "fastest", "fewest_changes"] = "balanced"
    max_cycle_min: float | None = None
    pace: float = 1.0
    bike: Literal["conventional", "ebike"] = "conventional"
    model_config = {"populate_by_name": True}


@app.get("/v1/health")
def health() -> dict:
    info = call_op("service_info")
    return {"ok": info["cycle_router"]["ok"], "cycle_router": info["cycle_router"], "rule_pack": info["rule_pack"],
            "tfl_key": bool(os.environ.get("TFL_APP_KEY")), "places": "google" if places.google_enabled() else "photon",
            "ops": len(OPS), "mcp": "/mcp"}


@app.get("/v1/places")
def search_places_route(q: str, session: str | None = None) -> dict:
    return places.search(q, 8, session)


@app.get("/v1/places/resolve")
def resolve_place_route(place_id: str, session: str | None = None) -> dict:
    d = places.google_details(place_id, session)
    if not d:
        raise HTTPException(404, "place not found")
    return d


@app.post("/v1/plan")
def plan(req: PlanRequest) -> dict:
    when = req.depart_at or datetime.now(LONDON)
    when = when.replace(tzinfo=LONDON) if when.tzinfo is None else when
    try:
        return plan_for_app(req.origin.model_dump(), req.destination.model_dump(), when, req.preference,
                            req.max_cycle_min, req.pace, req.bike)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"planning failed: {e}") from e


def _in_area(req: PlanRequest) -> None:
    for name, p in (("Start", req.origin), ("Destination", req.destination)):
        if not places.in_london(p.lat, p.lon):
            raise HTTPException(422, f"{name} is outside Greater London. {COVERAGE}.")


@app.post("/v1/plan/start")
def plan_start(req: PlanRequest) -> dict:
    _in_area(req)
    when = req.depart_at or datetime.now(LONDON)
    when = when.replace(tzinfo=LONDON) if when.tzinfo is None else when
    try:
        job = jobs.start(req.origin.model_dump(), req.destination.model_dump(), when, req.preference,
                         req.max_cycle_min, req.pace, req.bike)
        return jobs.app_view(job)
    except Exception as e:  # noqa: BLE001
        log.exception("plan start failed")
        raise HTTPException(502, f"planning failed: {e}") from e


@app.get("/v1/plan/job/{job_id}")
def plan_job(job_id: str) -> dict:
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "plan expired")
    return jobs.app_view(job)


@app.get("/v1/whats-new/{name}")
def whats_new_image(name: str) -> FileResponse:
    from . import whatsnew
    try:
        path = whatsnew.image(name)
    except whatsnew.WhatsNewError as e:
        raise HTTPException(404, str(e)) from e
    return FileResponse(path, media_type="image/png" if name.endswith(".png") else "image/jpeg",
                        headers={"cache-control": "public, max-age=86400"})


@app.get("/v1/app-updates/manifest")
def app_update_manifest(request: Request) -> Response:
    """Expo Updates protocol v1. 204 when nothing is published for this runtime version."""
    from . import appupdates
    h = request.headers
    if h.get("expo-protocol-version", "1") != "1":
        raise HTTPException(400, "Unsupported protocol version.")
    runtime, platform = h.get("expo-runtime-version", ""), h.get("expo-platform", "")
    if platform not in ("android", "ios") or not runtime:
        raise HTTPException(400, "Send expo-platform and expo-runtime-version.")
    host = h.get("x-forwarded-host") or h.get("host", "")
    base = f"{h.get('x-forwarded-proto', request.url.scheme)}://{host}"
    common = {"expo-protocol-version": "1", "expo-sfv-version": "0", "cache-control": "private, max-age=0"}
    m = appupdates.manifest(runtime, platform, base)
    if m is None:
        return Response(status_code=204, headers=common)
    if h.get("expo-current-update-id") == m["id"]:
        body, ctype = appupdates.multipart({"directive": {"type": "noUpdateAvailable"}})
    else:
        body, ctype = appupdates.multipart({"manifest": m, "extensions": {"assetRequestHeaders": {}}})
    return Response(body, media_type=ctype, headers=common)


@app.get("/v1/app-updates/cutline.apk")
def app_apk() -> FileResponse:
    from . import appupdates
    if not appupdates.APK.exists():
        raise HTTPException(404, "No APK built yet.")
    return FileResponse(appupdates.APK, media_type="application/vnd.android.package-archive",
                        filename="cutline.apk", headers={"cache-control": "no-store"})


@app.get("/v1/app-updates/{runtime}/{update}/{rel:path}")
def app_update_asset(runtime: str, update: str, rel: str) -> FileResponse:
    from . import appupdates
    try:
        path = appupdates.asset_path(runtime, update, rel)
    except appupdates.UpdateError as e:
        raise HTTPException(404, str(e)) from e
    return FileResponse(path, headers={"cache-control": "public, max-age=31536000, immutable"})


@app.get("/v1/reports/{report_id}/{name}.jpg")
def report_image(report_id: str, name: str) -> FileResponse:
    try:
        return FileResponse(reports.image(report_id, name), media_type="image/jpeg")
    except reports.ReportError as e:
        raise HTTPException(404, str(e)) from e


# ---------------------------------------------------------------- ops API
@app.get("/v1/ops")
def ops_index() -> dict:
    return {"ops": [o.describe() for o in list_ops()]}


@app.post("/v1/ops/{name}")
async def ops_call(name: str, request: Request) -> JSONResponse:
    if name not in OPS:
        raise HTTPException(404, f"unknown op '{name}'")
    raw = await request.body()
    try:
        args = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError as e:
        raise HTTPException(400, f"body must be JSON: {e}") from e
    try:
        result = await anyio.to_thread.run_sync(lambda: call_op(name, args))
    except ValidationError as e:
        return JSONResponse({"error": "invalid arguments", "details": json.loads(e.json())}, status_code=422)
    except ResolveError as e:
        return JSONResponse({"error": str(e)}, status_code=422)
    return JSONResponse(result)


# ----------------------------------------------------------------- pairing
class PairRequest(BaseModel):
    code: str
    client_name: str | None = None


@app.post("/auth/pair")
def pair(req: PairRequest, request: Request) -> dict:
    try:
        res = auth.redeem_pairing(req.code, _client(request), req.client_name)
    except PermissionError as e:
        raise HTTPException(429, str(e)) from e
    if not res:
        raise HTTPException(401, "invalid or expired pairing code")
    return res | {"mcp_url": f"{PUBLIC_URL}/mcp", "header": f"Authorization: Bearer {res['token']}"}


@app.get("/pair", response_class=HTMLResponse)
def pair_page(request: Request, code: str | None = None) -> str:
    if not code:
        return _page("Pair with Cutline", "<p>Open the pairing link you were given, or POST a code to /auth/pair.</p>")
    try:
        res = auth.redeem_pairing(code, _client(request))
    except PermissionError as e:
        return _page("Too many attempts", f"<p>{html.escape(str(e))}</p>")
    if not res:
        return _page("Link expired", "<p>This pairing link is invalid, expired or already used. Ask for a new one.</p>")
    cfg = json.dumps({"mcpServers": {"cutline": {"type": "http", "url": f"{PUBLIC_URL}/mcp",
                                                 "headers": {"Authorization": f"Bearer {res['token']}"}}}}, indent=2)
    return _page("Paired with Cutline", f"""
<p>Token for <b>{html.escape(res['name'])}</b>. It is shown <b>only once</b>; store it now.</p>
<pre>{html.escape(res['token'])}</pre>
<p>MCP endpoint: <code>{html.escape(PUBLIC_URL)}/mcp</code></p>
<p>Example client config:</p><pre>{html.escape(cfg)}</pre>
<p>Claude Code: <code>claude mcp add --transport http cutline {html.escape(PUBLIC_URL)}/mcp --header "Authorization: Bearer {html.escape(res['token'])}"</code></p>""")


def _page(title: str, body: str) -> str:
    return f"""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>{title}</title>
<style>body{{font-family:system-ui;max-width:680px;margin:2rem auto;padding:0 1rem;color:#16201A}}
pre{{background:#F1F3F0;padding:.75rem;border-radius:8px;white-space:pre-wrap;word-break:break-all}}
h1{{color:#14763F}}</style></head><body><h1>{title}</h1>{body}</body></html>"""


# MCP (mounted last: it owns /mcp; routes declared above take precedence).
app.mount("/", mcp_app)
