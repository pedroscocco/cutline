# ADR 0005: Local diagnostics first, native crash reporting next

- **Status:** Accepted
- **Date:** 2026-11-06

## Context

A rider reporting a phone failure should not need to reproduce it while an
agent watches a terminal. The app currently runs in Expo Go; the API and agents
share a Mac mini. Keep this first step small and avoid changing feature/UI work.

## Decision

Use a local SQLite event store (Python standard library), capped at 10,000 rows
and 14 days. Record structured phone request outcomes/timings, best-effort render
error component names, foreground JS timer delays, engine request timings and
warning/error source locations. Keep full existing server tracebacks in launchd
logs. Connect phone and engine requests using `x-cutline-request-id`.

The phone stores at most 100 unsent events with the existing AsyncStorage
library; retries use stable event IDs. Upload at most 25 events per request,
every 15 seconds and opportunistically on errors. Requests have a five-second
upload timeout. This is bounded, lossy diagnostics, not a guaranteed crash queue.

Expose recording, cursor reads, summaries and intentional text feedback as ops
through HTTP, MCP and CLI. Mark mutating MCP tools correctly. Existing ADR 0004
access policy applies; diagnostics remain on the tailnet, not an unauthenticated
public endpoint. No session replay, third-party upload, location/query/body,
error-message or raw-stack collection. Intentional feedback can contain private
text; it is retained locally. Existing text logs have their own privacy/retention
characteristics and are not sanitized or rotated by this change.

No hosted SDK installed yet. Prefer Sentry when introducing standalone builds
and needing symbolicated native crashes. PostHog is a possible later choice if
product analytics, funnels and replay become priorities. Do not build a native
crash collector or profiler ourselves. See the evidence and migration checklist
in [the diagnostics guide](../development/diagnostics.md).

## Consequences

An agent can triage without a dashboard or account. The hourly routine can use a
durable event cursor and produce evidence-backed PRs, but is not scheduled here.
Timers measure JS delays, not dropped frames, CPU or memory; request latency is
not time-to-visible-results. Expo Go observations must be labelled development
and compared with a release build before making production performance claims.
Unhandled async exceptions, event-handler errors, native crashes, OS kills,
startup failures before diagnostics mount and immediate fatal process exits are
not reliably collected. Offline events can be lost when the queue fills, storage
fails, or the process dies before persistence. Full source maps and build/release
identity will be required for hosted crash reporting.
