"""MCP adapter: every registered op becomes an MCP tool.

Transports
----------
* Streamable HTTP at ``/mcp`` on the API server (bearer token required; see
  ``cutline.auth``). Suitable for Tailscale Funnel.
* stdio (``cutline mcp``) for local agents on the same machine. The local
  process is trusted, so no token is needed.
"""

from __future__ import annotations

import functools

import anyio
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from .ops import list_ops

INSTRUCTIONS = """Cutline plans London journeys where you cycle with your own bike and may take it on trains.
Start with `best_journey` (one answer for a preference) or `plan_journeys` (ranked options).
Locations can be 'lat,lon', place names, stations or postcodes; use `search_places` to disambiguate.
Preferences: least_cycling (default for best_journey), fastest, fewest_changes, balanced.
Status meanings: allowed; not_guaranteed (allowed, space at staff discretion); uncertain (probably
allowed, a train time was estimated); unchecked (operator rules not covered). Options the rules
forbid are never ranked; they appear in `not_possible` with reasons. Times are London local.
Building blocks (find_stations_near, cycle_route, train_options, check_bike_rule, line_status,
station_info, list_bike_rules) let you run or audit the planner's steps yourself."""


def _threaded(fn):
    """Run blocking ops off the event loop while keeping the original signature for the schema."""
    @functools.wraps(fn)
    async def wrapper(**kwargs):
        return await anyio.to_thread.run_sync(functools.partial(fn, **kwargs))
    return wrapper


def build_server() -> MCPServer:
    server = MCPServer(name="cutline", title="Cutline bike + train routing", version="0.3.0",
                       instructions=INSTRUCTIONS)
    for o in list_ops():
        server.add_tool(_threaded(o.fn), name=o.name, title=o.title, description=o.description,
                        annotations=ToolAnnotations(title=o.title, readOnlyHint="write" not in o.tags, idempotentHint="write" not in o.tags,
                                                    openWorldHint=True))
    return server


def main_stdio() -> None:
    anyio.run(build_server().run_stdio_async)
