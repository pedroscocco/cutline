# ADR 0007: UI-thread motion, cached data, and production bundles in Expo Go

- **Status:** Accepted
- **Date:** 2026-11-06

## Context

On a real phone the app felt janky. The Plan-ahead slider jumped between the far ends
of the day, loads flashed, and Back rebuilt pages. A screen recording showed the slider
receiving single-frame positions around 100 px from its start while the finger sat near
840 px: `locationX` depends on the element under the touch. Phone diagnostics showed
the app running a development bundle, and a 15-second timeout replacing Home with an
error even though the answer was already known.

## Decision

**Motion and gestures** use Reanimated and Gesture Handler, both included in Expo Go.
The slider measures against itself on the UI thread and doesn't re-render during a drag.

**Data** uses TanStack Query with a persisted cache. Only queries marked `meta.persist`
reach the disk. Live status and plans do not: a stale disruption or a departed train
must not reappear on a cold start.

**Time-dependent status is never cached.** `bike_windows.status` is true only at the
moment of the call. The app caches a date's no-bikes windows, a fact about that date,
and derives the status from them and the current time, refreshed every 30 seconds and
on returning to the foreground.

**Screens stay mounted** under the top of the stack, so Back is instant and keeps its
scroll position.

**Production bundles in Expo Go.** Metro serves `--no-dev --minify`. Its manifest always
names the bundle `key: "bundle"`, and in production mode Expo Go treats a known key as
already downloaded, so a phone silently stops updating. `app/scripts/phone-proxy.cjs`
gives each build of the source its own key. It is a stopgap, removed when the app ships
as a standalone APK (AGENTS backlog item 1).

**React Native Web was considered and rejected for this work.** `react-native-maps` has
no web support, and the bugs that matter here are Android touch and rendering behaviour,
which Chrome can't reproduce: the slider's coordinates only went wrong under real touches.
Frames, video and on-device diagnostics are measured natively instead.

## Consequences

- Motion is measured with `app/scripts/motion-audit.py`. Its contact sheets found more
  than its numbers did.
- The emulator can't judge sustained smoothness: plain native scrolling reaches about
  7 fps there. Smoothness needs checking on a real phone.
- In production mode `console.log` is dropped, and red error screens don't appear.
  Failures surface through diagnostics (ADR 0005).
- Clearing Expo Go's storage also clears the app's settings and recents.
