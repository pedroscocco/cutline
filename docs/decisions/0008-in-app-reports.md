# ADR 0008: In-app reports with screenshots and an action log

- **Status:** Accepted
- **Date:** 2026-11-07
- **Amends:** [ADR 0005](0005-local-diagnostics.md)

## Context

The owner finds problems while using the app, and sending a screenshot and an
explanation by hand is slow. A report needs to be quick to make, show exactly what was
meant, and be joined to what the phone and server were doing at the time.

## Decision

Shaking the phone, or tapping with three fingers, opens a report. Three fingers is a
second way in, because a shake isn't always possible and Expo Go or a future build could
claim it. The screenshot is taken first, so nothing of ours covers it. The rider can draw
on it, pick a kind (looks wrong, bug, remove, add) and add a note.

Reports are ops, like everything else: `submit_report`, `list_reports`, `get_report`
and `update_report`. Each is a folder under `engine/.cache/reports/` with `report.json`
and JPEGs, so agents on this machine can open them directly. `get_report` joins a report
to diagnostics from the same phone session and request ids, and to engine log lines
from the same minutes. A client report id makes retries safe.

The action log (`app/src/report/trail.ts`) is an in-memory ring of the last 120 steps:
screens, tap positions as percentages, requests, plan results and errors.

All of this works in Expo Go, so it doesn't need a standalone build.

## Privacy

ADR 0005 keeps automatic diagnostics free of locations, queries and screenshots. That
still holds: the action log stays on the phone until the rider chooses to send a report,
and it never contains typed text. A report is deliberate, so it may hold free text and a
picture of the screen, which can show places, routes and the rider's location on a map.

Reports stay on this machine, in a gitignored folder, capped at 300, dropping finished
ones first. On the tailnet they are as open as the rest of `/v1`. Requests arriving
through a public proxy need a token (ADR 0004).

## Consequences

- A screenshot can't show a bad animation that has already finished. For those the
  note and the action log carry the evidence. A rolling screen recording would need
  a standalone build.
- The map is captured through `handleGLSurfaceViewOnAndroid`. That was verified on the
  emulator and needs confirming on a real phone.
- The shake threshold (2.2 g, three jolts in 0.9 s) is a first guess, tested only with
  simulated sensor readings.
- Production bundles have no red error screen, so `DiagnosticsRoot` now shows a Reload
  screen after a crash instead of leaving the rider on a blank page.
