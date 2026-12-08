# Cutline

Cutline is the provisional name for a London bike-first routing concept. It aims
to compare cycling the whole journey with routes where you cycle to a station,
take your bike on a permitted train or Overground service, and cycle the final
leg.

The important distinction is that the bicycle travels with you. A valid route
therefore depends not only on journey time, but on whether that bicycle is
allowed on the chosen operator, line, train, direction, station, and departure
at that time. Peak restrictions and practical access constraints must be
explainable rather than hidden.

Research, routing design and a technical spike are complete. The MVP is in
progress: an Android-first Expo app ([`app/`](app/README.md)) backed by the
Cutline engine and API ([`engine/`](engine/README.md)), self-hosted on a Mac mini
and reached over Tailscale.

## Start here

- [Product brief](docs/product-brief.md)
- [Phased plan](docs/plan.md)
- [Phase 2 feasibility report](docs/feasibility-report.md)
- [Phase 3 routing design](docs/routing-design.md)
- [Phase 4 spike report](docs/spike-report.md) and [spike code](engine/README.md)
- [Research questions](docs/research-questions.md)
- [Foundation decision record](docs/decisions/0001-project-foundation.md)
- [Spike routing approach decision record](docs/decisions/0002-spike-routing-approach.md)
- [MVP stack and best-effort planning decision record](docs/decisions/0003-mvp-stack.md)
- [Capabilities, MCP and agent auth decision record](docs/decisions/0004-capabilities-mcp-auth.md)

Detailed Phase 2 evidence:

- [Bicycle carriage and transit data](docs/research/bike-carriage-and-transit-data.md)
- [Maps and cycle routing](docs/research/maps-and-cycle-routing.md)
- [Prior art, standards, and validation](docs/research/prior-art-standards-validation.md)

## Status

Phases 1–4 are complete (spike report 2026-11-02). Phase 5 (MVP) is in
progress. The app plans real journeys with rider preferences (least cycling,
fastest, fewest changes, balanced) and per-leg bike-rule explanations with sources.
Trains come from a local timetable in layers: Network Rail's schedule and TfL's
Tube timetables, planned closures for the date, and live arrivals for the top
options leaving soon ([ADR 0010](docs/decisions/0010-local-timetable-layers.md)).
A routing benchmark of rider-reported trips (`cd engine && uv run cutline bench`)
measures every engine change.
Plans show the ride-only option at once and add trains as they answer. Search and
routing cover Greater London only ([ADR 0006](docs/decisions/0006-london-search-and-progressive-plans.md)).
Agents can use the same capabilities through MCP (token or pairing-code auth),
HTTP or the CLI.
See `AGENTS.md` for the current backlog.

## License

MIT, see [LICENSE](LICENSE). Bundled third-party pieces keep their own licenses:
the Archivo fonts (SIL OFL 1.1, `app/assets/fonts/LICENSE.txt`) and the Impeccable
skill in `.claude/skills/impeccable` (Apache 2.0).

## Diagnostics

Phone request failures/timings and engine warnings can be read by agents through
`diagnostic_events` and `diagnostic_summary`. See the [diagnostics and triage guide](docs/development/diagnostics.md)
for setup, feedback capture, profiling and the proposed hourly PR workflow.
