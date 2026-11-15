# Cutline engine and API

The routing engine and server for Cutline: the mobile app, agents (MCP), scripts
(HTTP) and the CLI all use the same capability layer (`cutline/ops/`). See
[ADR 0004](../docs/decisions/0004-capabilities-mcp-auth.md).

## Run

```sh
scripts/install-launchd.sh        # GraphHopper, API (:8787) and Metro as login services on this Mac
scripts/serve-api.sh              # or run the API in the foreground
uv run pytest                     # offline tests
```

Put the TfL key in `.env.local` (`TFL_APP_KEY=...`, gitignored).

## Capabilities

```sh
uv run cutline ops list
uv run cutline ops call best_journey origin="Holloway Road" destination="Kew Gardens" depart_at=2026-11-07T10:00
uv run cutline ops call check_bike_rule --json '{"line":"mildmay","stops":["Highbury & Islington","Hackney Central"],"depart":"2026-11-04T08:20","arrive":"2026-11-04T08:27"}'
curl -s localhost:8787/v1/ops                                  # schemas
curl -s -X POST localhost:8787/v1/ops/plan_journeys -H 'content-type: application/json' \
  -d '{"origin":"51.556,-0.1176","destination":"Hackney Central","preference":"least_cycling"}'
```

## Connect an agent (MCP)

1. On the Mac: `uv run cutline auth pair --name my-agent`. This prints a
   one-time code and link, valid for 15 minutes.
2. Redeem it: open the link, or
   `curl -X POST <server>/auth/pair -H 'content-type: application/json' -d '{"code":"ABCD-EFGH-JKLM"}'`.
   The token is shown once.
3. Configure the client, e.g. Claude Code:
   `claude mcp add --transport http cutline http://100.99.26.117:8787/mcp --header "Authorization: Bearer <token>"`

Local agents on the Mac can skip tokens and use stdio:
`claude mcp add cutline -- uv run --directory <repo>/engine cutline mcp`.

Manage access with `cutline auth list` and `cutline auth revoke <id-or-name>`.
Publishing over Tailscale Funnel is described in ADR 0004 (expose only `/mcp`,
`/auth/pair` and `/pair`).

## Original spike notes (Phase 4)

A throwaway vertical proof of the [routing design](../docs/routing-design.md).
It computes a cycle-only baseline and bike → train → bike hybrids for a London
journey using real OSM, TfL timetable and bike-rule data. It then explains
which options are allowed, which are withheld, and why.

Python here is a spike choice ([ADR 0002](../docs/decisions/0002-spike-routing-approach.md)),
not the app stack.

## Run it

Requirements: Java 17+, [uv](https://docs.astral.sh/uv/), internet access.

```sh
cd spike
./graphhopper/run.sh &            # first run downloads ~180 MB, imports London in about 15 s
uv sync
uv run pytest                     # offline rule/search tests
uv run cutline plan --from 51.5560,-0.1176 --to 51.5450,-0.0553 --at 2026-11-04T11:00
uv run cutline plan --from 51.5560,-0.1176 --to 51.5450,-0.0553 --at 2026-11-04T08:15 --pace 1.2
uv run cutline scenarios          # writes results/scenarios.md (+ .json)
```

Options: `--bike ebike`, `--pace 1.2` (rider 20% slower than GraphHopper),
`--no-tfl` (skip the TfL planner comparison). Set `TFL_APP_KEY` to raise TfL
rate limits. API responses are cached in `.cache/http/`, so reruns are
reproducible and fast. Delete that folder to fetch fresh data.

## Layout

| Path | Role |
| --- | --- |
| `cutline/model.py` | Decision, legs, candidates, provenance |
| `cutline/rules.json` | Versioned rule pack with sources and checked dates |
| `cutline/eligibility.py` | Closed-world interval evaluator + interchange rules |
| `cutline/calendar.py` | Restricted-day logic (gov.uk bank holidays, Europe/London) |
| `cutline/adapters/cycle_graphhopper.py` | Cycle legs (self-hosted GraphHopper) |
| `cutline/adapters/tfl.py` | Station index, backup timetable (Journey Planner), planned status, live arrivals, TfL bike-planner comparator |
| `cutline/adapters/darwin.py` | National Rail live departure boards (Darwin, via Rail Data Marketplace; `RDM_LDB_KEY`) |
| `cutline/timetable.py` | Local timetable: Network Rail schedule + TfL Tube/DLR, day resolution, journey search ([ADR 0010](../docs/decisions/0010-local-timetable-layers.md)) |
| `cutline/search.py` | Planner: local search over all station pairs, TfL backup pairs, ranking, planned/live overlays |
| `cutline/benchmark.py`, `benchmarks/trips.json` | Routing benchmark of rider-reported trips (`uv run cutline bench`) |
| `cutline/report.py` | Rider-facing explanation + audit lines |
| `cutline/appupdates.py` | Over-the-air updates and the APK for the standalone app (`app_updates`, `publish_app_update`, `/v1/app-updates/…`, ADR 0011) |
| `cutline/whatsnew.py`, `whatsnew/` | What's new entries and images, joined to the reports they resolve (`whats_new`, `add_whats_new`) |
| `scenarios.json` | 15 London scenarios |
| `results/` | Latest scenario and benchmark output (`*.md` committed; `*.json` regenerated locally) |

## Local timetable

Put Network Rail's full schedule extract (NWR Schedule, `CIF_ALL_FULL_DAILY_toc-full.json.gz`)
in `.cache/rdm/nwr-schedule/<date>/`, then `uv run cutline timetable build`. That also
fetches TfL's Tube and DLR timetables, which the API server refreshes weekly. Without the
stores, plans fall back to TfL's Journey Planner per station pair.

## Adding or changing a rule

Edit `cutline/rules.json`. Cite a `source` with a `checked` date. Write any
reading of ambiguous wording into `interpretation`. Add a fixture to
`tests/test_rules.py` for each new rule and each exception it interacts with.

## Diagnostics

Phone request failures/timings and engine warnings can be read by agents through
`diagnostic_events` and `diagnostic_summary`. See the [diagnostics and triage guide](../docs/development/diagnostics.md)
for setup, feedback capture, profiling and the proposed hourly PR workflow.

## Rider data

`.state/` holds the rider's own data and is gitignored. Unlike `.cache/`, don't clear
it casually. Today it holds saved places (`saved_places.json`), managed through the
`list_saved_places`, `save_place` and `remove_saved_place` ops. A saved place's name
works wherever a place is asked for, so an agent can plan "to Work".

