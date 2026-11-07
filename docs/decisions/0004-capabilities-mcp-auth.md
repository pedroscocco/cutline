# ADR 0004: One capability layer, many adapters (HTTP, MCP, CLI) and agent auth

- **Status:** Accepted
- **Date:** 2026-11-03

## Context

The owner wants agents and bots to use Cutline the way the app does: a simple
"route between two points with a preference" tool first, and eventually every
feature a person can see in the app. External agents may connect through
Tailscale Funnel, so the server must not be open to the whole internet.

## Decision

### Capability layer (`engine/cutline/ops/`)

Every user-visible feature is an **op**: a plain typed Python function
registered with `@op(group, title=...)`. The registry derives the argument
model and JSON schema from the signature (pydantic `Annotated[..., Field]`).
Ops contain no transport code. Adapters contain no business logic.

| Group | Ops |
| --- | --- |
| journeys (primary) | `best_journey`, `plan_journeys`, `compare_preferences` |
| places (primary) | `search_places` |
| network | `find_stations_near`, `cycle_route`, `train_options`, `station_info` |
| rules | `check_bike_rule`, `list_bike_rules` |
| live | `line_status` |
| system | `service_info` |

Locations are strings: `lat,lon`, a place name, a station or a postcode.
Stations accept NaPTAN ids or names. Resolvers report how each input was
resolved, so agents can check.

Agent outputs use a compact shape (`serialize.option_brief`): a one-line
summary, plain-English steps, numbers, status, warnings and sources, with no
polylines unless asked. The app keeps its full shape (`serialize.option_json`).

### Adapters

| Adapter | Entry | Notes |
| --- | --- | --- |
| HTTP | `GET /v1/ops`, `POST /v1/ops/{name}` | Schemas included; 422 with details on bad args |
| MCP (remote) | `POST /mcp`, streamable HTTP, stateless, JSON responses | One tool per op, read-only annotations, server instructions |
| MCP (local) | `cutline mcp` (stdio) | Trusted local process, no token |
| CLI | `cutline ops list`, `cutline ops call <op> k=v`, `--json` | Same validation as HTTP |
| App | `/v1/plan`, `/v1/places` | Thin wrappers over the same functions |

Adding a feature means writing one op function. It then appears in the CLI,
HTTP and MCP automatically, and tests assert that coverage.

### Authentication

- **Bearer tokens** (`cut_…`). Only SHA-256 hashes are stored, in
  `engine/.secrets/auth.json` (gitignored, mode 600). Scopes are `mcp` and `api`.
- **Pairing**: the owner runs `cutline auth pair --name <client>` on the Mac.
  It prints a single-use code (`ABCD-EFGH-JKLM`, 15 min TTL) and a link. An agent
  redeems the code at `POST /auth/pair`. A person opens `/pair?code=…`, which
  shows the token once with ready-made MCP config. Failed redemptions are
  rate-limited per client (10 per 10 min).
- `cutline auth issue|list|revoke` for direct management.
- **Policy:** `/mcp` always requires a token.
  - `/v1` stays open to direct connections (localhost, LAN, tailnet), which is
    what the mobile app uses.
  - `/v1` requires a token for any request that came through a proxy without a
    tailnet identity (e.g. Tailscale Funnel), or for everyone when
    `CUTLINE_API_AUTH=required`.
- **Funnel exposure** (when wanted): publish only `/mcp`, `/auth/pair` and
  `/pair`, and set `CUTLINE_PUBLIC_URL` to the Funnel URL:

```sh
tailscale funnel --bg --set-path /mcp       http://127.0.0.1:8787/mcp
tailscale funnel --bg --set-path /auth/pair http://127.0.0.1:8787/auth/pair
tailscale funnel --bg --set-path /pair      http://127.0.0.1:8787/pair
```

## Consequences

- Clients that can send headers work today: Claude Code, Codex, custom bots
  and agent SDKs, curl.
- Hosted connectors that require OAuth (claude.ai, ChatGPT) need an OAuth layer.
  Planned approach: implement the MCP SDK's authorization-server provider and
  use the pairing code as the consent step, issuing the same tokens.
- DNS-rebinding host checks in the MCP transport are disabled, because bearer
  auth replaces them and the Funnel/tailnet hostnames vary.
- Ops are synchronous and run in worker threads. Planning stays ~3–4 s warm
  (TfL-bound). Concurrent agent load is limited by TfL rate limits, not the server.
