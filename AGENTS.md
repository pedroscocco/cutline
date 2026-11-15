# Cutline repository guide

Read these files before proposing or implementing work:

1. `README.md`
2. `docs/product-brief.md`
3. `docs/plan.md`
4. `docs/feasibility-report.md`
5. `docs/routing-design.md`, `docs/spike-report.md` and
   `docs/decisions/0003-mvp-stack.md`
6. `PRODUCT.md` (product truth for design work) and, once it exists, `DESIGN.md`
7. the detailed research note relevant to the task

## Current project position

Phases 1–4 are complete. **Phase 5 (MVP) is in progress**: an Expo app in
`app/` talks to the engine API in `engine/`, self-hosted on the owner's Mac
mini and reached over Tailscale ([ADR 0003](docs/decisions/0003-mvp-stack.md)).
Every feature is a typed op in `engine/cutline/ops/`, exposed through HTTP, MCP
and the CLI ([ADR 0004](docs/decisions/0004-capabilities-mcp-auth.md)).

**Architecture rule:** new features are written as ops (`@op(...)` functions)
first. The app endpoints, MCP tools and CLI only adapt them. An agent must be
able to do everything a person can do in the app.

Cutline compares cycling all the way with carrying the rider's own bicycle on
eligible rail or Overground services and cycling the final leg. A route is only
valid when its bicycle carriage and station traversal are supported for the
specific bicycle, service, direction, stations and time.

## Working constraints

- Treat `unknown` as distinct from `allowed`. Best effort is expected: show
  uncertain or estimated options with clear warnings, ranked below confirmed
  ones, and never label them allowed. **Hard line:** never present a leg the
  rules definitely forbid as an option.
- Rank by the rider's preference (least cycling, fastest, fewest changes,
  balanced). Do not frame results as "cycling wins".
- Preserve source provenance, source dates and native identifiers through every
  routing decision and explanation.
- Keep cycle routing, transit schedules, carriage rules and live disruption as
  separate inputs with explicit adapters.
- Do not infer bicycle access from generic accessibility or step-free data.
- Do not use undocumented consumer endpoints or public OSMF tile/Nominatim
  services as production infrastructure.
- Stack (ADR 0003): Expo/React Native app, Python FastAPI engine, self-hosted
  GraphHopper, all on the Mac mini. Keep it simple; record changes as ADRs.
- Never cache a bike status that depends on the time; cache the day's windows and
  derive it.
- Never commit secrets. The TfL and Google Maps keys live in `engine/.env.local`
  (gitignored). Other credentials the owner shares (logins, one-time codes) are in
  the "cutline agent" 1Password vault: `engine/scripts/secret ITEM/FIELD`
  ([ADR 0009](docs/decisions/0009-agent-secrets-1password.md)).
- Add consequential technical or contractual choices as decision records.
- Update `README.md` and `docs/plan.md` when a phase gate changes so the next
  agent can identify the current task without relying on conversation history.

## Immediate next work

Phase 5 backlog, in rough priority order:

1. Standalone Android app ([ADR 0011](docs/decisions/0011-standalone-app-and-updates.md)):
   the APK is installed from `https://pedros-mac-mini.tailda9556.ts.net:8788/v1/app-updates/cutline.apk`
   and updates over the air from the engine. **After an app change, publish it:**
   `cutline ops call publish_app_update --json '{"message": "..."}'`. A native change
   (new native library, plugin, Expo upgrade) needs `app/scripts/build-apk.sh` and a reinstall.
   Next: retire the Expo Go phone proxy once the owner has moved to the APK.
2. Keep the local timetable fresh ([ADR 0010](docs/decisions/0010-local-timetable-layers.md)).
   Plans use Network Rail's schedule (NWR Schedule, Rail Data Marketplace) and TfL's
   Tube timetables; `cutline timetable build` rebuilds them, and `timetable_status`
   shows the extract date. The extract is downloaded by hand, or by the agent from the
   portal (sign-in: `scripts/secret Raildata/password` and `Raildata/one-time-password`,
   ADR 0009). The Download button asks
   `/ContractManagementService/cloudstore/generate/signedurl/download` for a 30-minute
   Google Cloud link. That is the portal's own undocumented API: fine for development,
   not for production. Next: RDM push delivery plus the daily update files. Also
   subscribed: NWR CORPUS, NationalRail Knowledgebase Stations (`RDM_KB_STATIONS_KEY`)
   and Live Departure Board (Darwin, `RDM_LDB_KEY`, used for live National Rail,
   Overground and Elizabeth line trains), both API products with an `x-apikey` header,
   keys in `engine/.env.local`. A product's key comes from the portal's
   `/ContractManagementService/data/consumption/prerequisite/{product}` (the
   Specification tab).
3. Routing benchmark: add every trip a rider says was planned badly (`add_benchmark_trip`,
   `benchmarks/trips.json`) and run `cutline bench` after engine changes. Citymapper's
   Trains tab is a good source of candidate routes. It is not installed on the
   emulator yet, because installing it needs a Google sign-in.
4. A share action for a route.
5. OAuth for hosted MCP connectors (claude.ai, ChatGPT): the MCP SDK
   authorization-server provider, with the pairing code as consent.
6. App features to mirror as ops when added (history).

Reports filed from the app are in `list_reports`. Check new ones when starting work, and
close them with `update_report` ([how](docs/development/diagnostics.md#in-app-reports)).
After every change the rider can see, add a What's new entry (`add_whats_new`, with the
report ids it resolves and a cropped screenshot in `engine/whatsnew/`). The app shows
the newest entry once, so the rider learns what changed and that their report was fixed.
A 5-minute heartbeat posts new ones to the working thread
([report heartbeat](docs/development/diagnostics.md#report-heartbeat)).

Design work uses the Impeccable skill (`.claude/skills/impeccable/`). `init` is
done (`PRODUCT.md`) and the owner chose **the cut line** (`design/impeccable/13-decision.md`).
It is built in the Expo app and `DESIGN.md` records it. Finish-review captures live in
`.impeccable/review/`; real-device checks of the signature motion are still open. Earlier boards in `design/a-*` and
`design/b-*` are evidence, not a committed identity.

Engine: `cd engine && uv run pytest`, then `uv run cutline bench` for routing changes. App: `cd app && npx tsc --noEmit && npx expo lint`.
Also `npm run test:lines`, and `npm run audit:motion -- <label>` for motion and loading.
The phone runs the standalone APK, so publish app changes with `publish_app_update`. Expo Go
still works through the `com.cutline.metro` launchd service in CI mode: restart it after app
changes (`launchctl kickstart -k gui/$(id -u)/com.cutline.metro`) and reopen Expo Go.
The engine is at `https://pedros-mac-mini.tailda9556.ts.net:8788` (Tailscale serve) and
`http://100.99.26.117:8787`.
Before trusting a test, confirm the app is running the new bundle
([ADR 0007](docs/decisions/0007-motion-and-data.md)).
Drive the Android emulator with `agent-device` (see `app/README.md`).
