# ADR 0003: MVP stack and best-effort planning

- **Status:** Accepted
- **Date:** 2026-11-03

## Context

The owner wants a mobile app with a map, Android first (Pixel), iPhone
supported, self-hosted on their Mac mini and reached over Tailscale. They also
changed the product framing after the spike:

- The app is for journeys where cycling the whole way is unattractive (longer
  trips, rain, tiredness). Ranking must follow a **rider preference**, such as
  least cycling, not "which mode wins".
- Planning must be **best effort**. When exact data is missing (days ahead,
  feed gaps), show an estimate and say so. Don't withhold the option.

## Decision

**Client:** React Native with Expo (SDK 58, TypeScript), in `app/`. The map is
`react-native-maps`, so Google Maps on Android and Apple Maps on iOS. Expo Go
works with no API keys. Development uses the local Android emulator, driven by
[`agent-device`](https://github.com/callstackincubator/agent-device) for
screenshots and UI automation.

**Server:** the Python engine from the spike (`engine/`) with a small FastAPI
layer (`cutline/api.py`), plus self-hosted GraphHopper. Both run on the Mac
mini as launchd user agents (`engine/scripts/install-launchd.sh`). The phone
reaches them at the Mac mini's Tailscale address. GraphHopper is light for
London: a ~90 MB graph that imports in ~15 s. Komoot also builds on
GraphHopper, which supports keeping it.

**Place search:** TfL Journey Planner disambiguation plus StopPoint search,
served by `/v1/places`. No public Nominatim.

**Planning semantics (best effort with one hard line):**

- Ranking modes: `balanced`, `least_cycling`, `fastest`, `fewest_changes`, plus
  an optional cap on total cycling minutes and a rider pace factor.
- If the timetable source can't answer for the requested day, the engine uses
  the same weekday's timetable (Sunday for public holidays) and labels every
  time *estimated*.
- If a rule depends on a train time the source doesn't give, the engine
  estimates it from distance and reports a *best guess* ("probably
  allowed/not allowed").
- **Hard line:** a leg the published rules definitely forbid is never shown as
  an option. It appears only under "Not possible with a bike", with the reason.
- Uncertain or unchecked options stay visible with warnings, always ranked
  below confirmed options, and are never labelled "allowed".
- Live mode (within 3 h of now) attaches TfL line status to each option.

## Consequences

- Day-to-day use currently needs Metro running on the Mac mini (the
  `com.cutline.metro` launchd service, or `app/scripts/dev-phone.sh`) and Expo Go
  on the phone. A standalone APK needs
  either a Google Maps Android API key, or a switch to MapLibre with free OSM
  vector tiles (e.g. OpenFreeMap or self-hosted Protomaps). That switch is the
  planned next step and needs a development build, not Expo Go.
- The API has no authentication. It is reachable on the LAN and tailnet only.
  Add a shared token before exposing it any further.
- Station facility data (lifts, escalators, ramps) is shown as information
  only. It never implies bike permission.
- The National Rail schedule adapter (Rail Data Marketplace) remains pending
  credentials. Estimates cover the gap.
