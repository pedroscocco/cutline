# Cutline app (Expo / React Native)

Android-first map app for bike + train journeys in London. It talks to the
engine API in [`../engine`](../engine/README.md). See
[ADR 0003](../docs/decisions/0003-mvp-stack.md) for the stack and planning
semantics.

## Install it on your phone (standalone APK)

With Tailscale on, open
`https://pedros-mac-mini.tailda9556.ts.net:8788/v1/app-updates/cutline.apk` on the phone
and install it (allow installs from the browser once). The app talks to the engine over
Tailscale HTTPS and updates itself: it checks the Mac mini when it launches and whenever it
returns to the front, and reloads into a newer update ([ADR 0011](../docs/decisions/0011-standalone-app-and-updates.md)).

- Ship a JavaScript change: `cd ../engine && uv run cutline ops call publish_app_update --json '{"message": "..."}'`.
- Ship a native change (new native library, plugin, Expo upgrade): `scripts/build-apk.sh`,
  then install the APK from the link again. `app_updates` lists what is published.
- Secrets stay out of git: the Maps key is `GOOGLE_MAPS_ANDROID_API_KEY` in `.env.local`,
  and the signing key is `~/.cutline/android/cutline-release.jks` (password in the Keychain).

## Use it on your phone (Expo Go over Tailscale)

1. The services run on the Mac mini and start at login, installed by
   `../engine/scripts/install-launchd.sh`. That includes Metro, on the Tailscale
   IP, pointing the app at the engine's Tailscale HTTPS address.
2. On the phone, with Tailscale on, open Expo Go and enter
   `exp://100.99.26.117:8081`.
3. Metro serves a production bundle in CI mode, with no live reload. After changing
   app code, restart it (`launchctl kickstart -k gui/$(id -u)/com.cutline.metro`).
   `scripts/phone-proxy.cjs` sits in front of Metro so new builds actually reach Expo Go
   ([ADR 0007](../docs/decisions/0007-motion-and-data.md)), and serves `/cutline-build`.
   The app checks that on launch and whenever it returns to the foreground, and
   reloads itself into a newer build (`src/freshness.ts`), so the phone needs no
   force-stop. Settings → About shows the build the phone is running.

## Develop with the Android emulator

```sh
emulator -avd EbbFlow_Pixel_9a_API_36 &           # or any AVD
adb emu geo fix -0.1176 51.5560                   # put the emulator in Holloway
./scripts/dev-phone.sh                            # or: npx expo start
agent-device open "exp://100.99.26.117:8081" --platform android
agent-device snapshot -i                          # UI tree with @refs
agent-device screenshot /tmp/cutline.png
```

`npx tsc --noEmit` type-checks the app and `npx expo lint` lints it.

## Motion and loading

- Animation and gestures run on the UI thread with Reanimated and Gesture Handler.
  Never put a value that changes during a drag in the props of a component holding a
  gesture: re-rendering it rebuilds the gesture.
- Data goes through the hooks in `src/query.ts` (TanStack Query). Only queries marked
  `meta.persist` reach the disk.
- Never cache a status that depends on the time. Cache the day's windows and derive
  the status with `bikesAt` (`src/clock.ts`). `npm run test:lines` covers it.

`npm run audit:motion -- <label>` walks the app on the emulator, records each step and
writes frame stats and contact sheets to `/tmp/cutline-audit/<label>/`. Look at the
sheets: most problems found so far were visible there and invisible in the numbers.
The emulator's frame rate can't be trusted for sustained motion: plain native
scrolling only reaches about 7 fps there, so judge smoothness on a real phone.

## Reporting a problem from the app

Shake the phone, or tap with three fingers. Draw on the screenshot, pick a kind, add a
note and send. It reaches the engine as a report with the recent actions attached (see
[in-app reports](../docs/development/diagnostics.md#in-app-reports)). `trail()` in
`src/report/trail.ts` adds a step to that log: never pass it typed text.

## Screens

- **Home:** today's Overground bike windows on the cut line, saved places (tap to go,
  long press to edit, or edit in Settings), recent places, "Where to?", and Now or Later.
- **Search:** Google Places when the server has a key, otherwise Photon, plus
  postcodes and stations, Greater London only.
- **Plan ahead:** a day strip showing each day's cuts, and a scrubbable line.
- **Results:** ride-only first, trains arriving as they are checked. The plate
  shows riding and total as equal figures, ranked by the chosen preference. Tap a
  row to promote it. Options the rules forbid show as "Not allowed" with the
  reason, plus the first legal train when a peak window blocks the trip.
- **Route:** map strip, leave-by time, and the leg-by-leg spine with the bike rule,
  source and checked date for each train. "Start ride in Maps" hands off to Google
  Maps.
- **Settings:** cycling cap, pace, bike type, server address and how to report a problem.

The design system is in [`../DESIGN.md`](../DESIGN.md).

## Diagnostics

Phone request failures/timings and engine warnings can be read by agents through
`diagnostic_events` and `diagnostic_summary`. See the [diagnostics and triage guide](../docs/development/diagnostics.md)
for setup, feedback capture, profiling and the proposed hourly PR workflow.
