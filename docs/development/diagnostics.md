# Phone diagnostics and agent triage

Implementation: [ADR 0005](../decisions/0005-local-diagnostics.md). No new hosted
service or runtime dependency. Restart the API and reload the app to enable it;
this change does not restart the other agent's running development session.

## When the rider says “it broke”

From `engine/`:

```sh
uv run cutline ops call diagnostic_summary
uv run cutline ops call diagnostic_events after=0 limit=100
uv run cutline ops call report_feedback --json '{"note":"Later picker stopped responding around 14:20"}'
```

The same names are MCP tools and `POST /v1/ops/{name}` calls. A chat agent can
record rider feedback too. Link an optional phone `session` to the feedback if known.
For anything filed from the phone, see [in-app reports](#in-app-reports). Do not interpret arbitrary chat
history as automatically ingested bug reports.

`diagnostic_events` is oldest-first. Page with `next_cursor` until caught up.
Events have UTC `occurred_at` (phone clock) and `received_at` (server clock), a
sequence, phone session, development/release label and optional request ID.
`cursor_expired` means retention evicted an unprocessed range: flag the gap.
Phone clocks may be wrong; use received time and request IDs to corroborate.
For identifiable app bundles, start Metro/build with `EXPO_PUBLIC_BUILD_ID`
set to the source commit SHA or another release identifier. It defaults to
`unknown`; it is not a verified source fingerprint and must be recorded in PR evidence.

Match an app request's `request_id` to the engine event. App duration includes
network, server work and response JSON decoding; engine duration ends when the
response is ready. A large difference suggests transport/serialization costs,
not proof of one specific bottleneck. Routes use templates; query text and job
IDs are omitted. Summary percentiles cover **all retained events**, grouped by
source, environment and route, with sample counts. They are not an hourly window
or a benchmark. Use raw events for a bounded time window and adequate samples.

Warnings/provider failures can occur inside otherwise successful responses.
`server_error` indexes their Python module, function, line, severity and time,
without copying the sensitive message. Read the matching narrow window from:

```sh
tail -n 120 .cache/logs/com.cutline.api.log
```

Unhandled HTTP tracebacks include request IDs in that log. The existing text log
may include locations/provider URLs: inspect locally and redact before PRs.
Diagnostics DB: `engine/.cache/diagnostics.sqlite3` (gitignored); override with
`CUTLINE_DIAGNOSTICS_DB`. Expired records are pruned on writes/reads; the database
is not automatically deleted while the server is idle. File pages may remain on
disk after row deletion; this is a retention policy, not secure erasure. Queue
cap is 100 phone events and server cap is 10,000. Heavy usage can evict earlier
than 14 days. Diagnostics store failures do not fail normal engine requests.

## In-app reports

Shake the phone, or tap with three fingers, on any screen. The app takes a screenshot,
lets the rider draw on it and add a note, and sends it with its recent actions
([ADR 0008](../decisions/0008-in-app-reports.md)).

```sh
cd engine
uv run cutline ops call list_reports --json '{"status":"new"}'
uv run cutline ops call get_report --json '{"report_id":"<id>"}'
uv run cutline ops call update_report --json '{"report_id":"<id>","status":"done","resolution":"Fixed in abc123"}'
```

After a fix the rider can see, add a What's new entry naming the reports it resolves.
The app shows it once, with the rider's own words and "Fixed". Put a cropped emulator
screenshot (2:1, 720×360 JPEG) in `engine/whatsnew/` first, or leave the image out to
show the Cutline mark:

```sh
uv run cutline ops call add_whats_new --json '{"title":"Change the start from results","points":["Tap the trip title."],"report_ids":["<id>"],"image":"change-ends.jpg"}'
```

`get_report` joins the report to its evidence: `image_files` (local paths and URLs for
`screen` and `marked`), `actions` (what the rider did, oldest first), `diagnostics`
(this phone session plus the engine's side of the same request ids) and `server_log`
(engine log lines from the same minutes). Open `marked.jpg` first: it shows what the
rider pointed at. A screenshot can't show a bad animation that has already finished,
so read the note and the actions for those.

### Report heartbeat

A launchd job (`com.cutline.report-heartbeat`, installed by
`engine/scripts/install-heartbeat.sh`) runs `engine/scripts/report-heartbeat.py`
every 5 minutes. The script uses only the standard library and only reads the report
folders, so a check that finds nothing does no network work and costs nothing. When a report is `new` and
hasn't been announced, it POSTs the ids once to `CUTLINE_REPORTS_WEBHOOK`, set in
`engine/.env.local` because it holds a token. That URL belongs to a T3 Code scheduled
task, "Cutline reports inbox", bound to the agent's working thread. Its prompt tells the
agent to pick up the new reports, fix them, commit and close them. A report still `new`
an hour after it was announced is sent again. Which reports have been announced is
kept in `engine/.state/report-heartbeat.json`. The log is
`engine/.cache/logs/com.cutline.report-heartbeat.log`. Use `--dry-run` to see what it
would send, and `install-heartbeat.sh uninstall` to stop it.

## Performance evidence

Request timers identify waiting; `js_stall` means a foreground one-second timer
was delayed by over 250ms (suspend/resume and pauses over 10s excluded). It is a
hint, not a CPU profile, FPS measurement, ANR detector or complete hang detector.
Render errors include component names only, and are rethrown to preserve normal
Expo error handling. Fatal delivery is best effort. Other JS exceptions and
native crashes require further instrumentation/Sentry or device logs.

Use the installed `agent-device` CLI for a reproducible UI flow. These command
forms were checked against its installed help (0.21.36):

```sh
agent-device open "exp://100.99.26.117:8081" --platform android --foreground
agent-device logs start
agent-device logs mark "before route search"
agent-device perf frames --json
agent-device perf memory sample --json
# Perform the same flow using snapshot refs, then capture again.
agent-device perf frames --json
agent-device perf memory sample --json
agent-device screenshot /tmp/cutline-after.png
agent-device logs path
agent-device close
```

Read `agent-device help react-devtools` for React render profiles and
`agent-device help perf` for Android Simpleperf/Perfetto. Respect unsupported
capture results; do not report a trace that was not captured. Expo Go native
measurements include the Expo host. No device performance baseline was measured
as part of this instrumentation change.

For speed PRs, repeat the same journey on the same device/build/network. Separate
cold/warm cache runs; record at least five runs, raw timings, median, range and
failures. Capture time to first visible option and full completion separately;
API duration alone cannot establish either. Compare a release build before
claiming that a development-build improvement fixes production sluggishness.

## Hosted services evaluated (2026-11-06)

**Recommendation:** local diagnostics now, Sentry with the standalone build.
Sentry's [Expo integration](https://docs.expo.dev/guides/using-sentry/) documents
error stacks, device/version context and source-map uploads. Its
[Developer plan](https://sentry.io/pricing/) is free; confirm current quotas and
feature availability when enabling profiling/replay. Native-only features cannot
be validated in Expo Go. Avoid self-hosting Sentry for this single-owner MVP.

[PostHog React Native](https://posthog.com/docs/libraries/react-native) combines
analytics, error tracking and replay. Its [current pricing](https://posthog.com/pricing)
includes 1M analytics events, 100K exceptions and 5K recordings monthly. That is
ample for this prototype, but product funnels/replays are not the present need.
Native integrations also require a compatible build. Do not install both by
default, or turn on replay/autocapture without deliberately configuring masking.

Before enabling Sentry: create the project; use its SDK with Expo-compatible
versions; upload source maps on each build; tag source SHA/build/environment;
keep upload credentials server-side; disable default PII and scrub URLs, queries,
coordinates and request bodies; trigger a controlled JS error and native crash
in a test build and verify symbolication/delivery. Leave replay and detailed
profiling off until there is a specific investigation and a verified plan quota.

## Next step: hourly agent contract (not scheduled)

1. Keep a private checkpoint and triage ledger outside source control. Read pages
   after the last cursor, recording each disposition before advancing it. Record
   expired cursor gaps. Never silently treat “no phone uploads” as healthy.
2. Group repeat failures by route/outcome/component or engine source location.
   Match related phone/server request IDs. Check feedback and existing open PRs
   before working so each hourly run does not create a duplicate PR.
3. Pick one reproducible problem; reproduce with agent-device where useful.
   Preserve a screenshot/video, relevant redacted logs, build SHA, device/build
   type, exact steps and performance samples before editing.
4. Make a small fix in an isolated checkout/branch. Run engine tests, app
   typecheck and lint as relevant. Repeat the same reproduction and capture
   after evidence. If reproduction or verification is blocked, file a triage
   finding rather than claim the bug is fixed.
5. Open a PR with symptom, cause, change, before/after evidence, test results and
   any visual decision for the owner. No automatic merge. Do not change routing
   eligibility to improve speed. Do not invent daily work if no issue is found.
6. Advance checkpoints after durable triage, track pending PRs separately and
   prevent overlapping runs. Cap time and scope per run; stop on conflicting
   feature work. Scheduling, checkout automation, GitHub publishing and merging
   are deliberately a separate next step.

## Verification

```sh
cd engine && uv run pytest
cd ../app && npx tsc --noEmit
npm run test:diagnostics
npm run lint
```

The diagnostics client test checks query redaction, bounded persistence, failed
upload retention and successful batch acknowledgements without a live phone.
Engine tests exercise retries, cursor reads, retention, concurrent writes,
request correlation, feedback, warning indexing and storage-failure isolation.
