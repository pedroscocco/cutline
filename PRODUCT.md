# Product

<!-- impeccable:product-schema 1 -->

## Platform

android

One design language built around Android conventions (primary device: Google
Pixel). The same design ships unchanged to iPhone; it does not adapt per OS.
Confirmed with the owner 2026-11-03.

## Users

A London cyclist with their own conventional, non-folding bike. They already use
a normal journey planner for short hops and open Cutline when riding the whole
way is unattractive: the trip is far (a day trip, the start of a weekend hike),
it is raining, or they are tired. Their job is to get there with less riding,
using trains that will actually let the bike on, for a trip now or planned ahead.
Confirmed with the owner 2026-11-03. The audience is deliberately narrow; daily
peak commuters and out-of-London touring were offered and not added as primary.

## Product Purpose

Cutline compares riding all the way with routes where you ride to a station,
take your bike on an eligible train or Overground service, and ride the final
leg. It ranks options by the rider's chosen preference and explains, per train
leg, whether the bike is allowed at that time, direction and station, with the
source. Success: the rider gets one trustworthy answer quickly and is never sent
onto a train their bike is not allowed on.

## Positioning

No mainstream planner combines riding with trains that your own bike is legally
allowed on, for the specific service, direction, station and time, with an
explanation and source. Cutline's mechanism is a rule-first planner: published
bike-carriage rules are encoded with provenance, and every train leg is checked
against them before it can be offered.

## Operating Context

- Used on a phone, outdoors and on the move, often just before setting off or
  while standing with the bike. Also used at home to plan a weekend trip.
- Trips involve London Overground, Elizabeth line, DLR, permitted Tube sections,
  Thameslink and Great Northern. Weekday peak windows (07:30–09:30 and
  16:00–19:00 on the Overground) are the most common blocker.
- Riding legs are handed to a maps app for navigation; Cutline is not turn-by-turn.
- The server runs on the owner's Mac mini and is reached over Tailscale. Agents
  can use every capability through MCP (see `docs/decisions/0004-capabilities-mcp-auth.md`).

## Capabilities and Constraints

- Ranking preferences: least cycling, fastest, fewest changes, balanced. Optional
  cap on total cycling minutes, rider pace factor, and bike type (conventional or
  non-folding e-bike).
- Four bike-permission states per train leg:
  - allowed;
  - allowed but space not guaranteed;
  - unknown/unconfirmed, with a best guess when only a time was estimated;
  - not allowed, with the reason.

  Unconfirmed is never presented as allowed. A leg the rules definitely forbid is
  never offered as an option. It is shown only as "not possible", with the reason
  and the earliest legal alternative.
- Best effort: when exact timetables are unavailable, times are estimated from
  the same weekday's service and labelled as estimated.
- Live: TfL line status within three hours of now.
- Place search: Google Places when a key is configured, otherwise Photon
  (OpenStreetMap), plus postcodes and stations; current location as the default start.
- Station facility facts (lifts, escalators, gates, ramps) are informational
  only and never imply bike permission.
- Coverage: Greater London only, for search and routing (ADR 0006). Beyond it the rider just
  takes a train, so Cutline doesn't need to plan that part.
- Stack: Expo (React Native, TypeScript) app; Python FastAPI engine with
  self-hosted GraphHopper (see ADR 0003).
- Open: the National Rail timetable feed (pending Rail Data Marketplace access).

## Brand Commitments

- Name: "Cutline" is **provisional** and may change (open decision, confirmed
  2026-11-03).
- No voice, identity or visual commitments exist yet.
- Must not use TfL's roundel, the Johnston typeface or TfL trade dress, or imitate
  Citymapper's identity.

## Evidence on Hand

- Real journeys computed by the engine:
  - Holloway → Kew Gardens, Saturday 10:00: ride 7 min, Mildmay line 10:14–10:56,
    arrive 10:58.
  - Holloway → Hackney, weekday 08:15: Mildmay trains blocked until 09:31 by the
    peak rule.
- Scenario results: `engine/results/scenarios.md`.
- Earlier design explorations: `design/a-strip-map/`, `design/b-one-answer/`.
  They are evidence of what was tried, not a committed identity.
- No users, testimonials, press, metrics or partnerships exist. Do not fabricate any.

## Product Principles

1. One trustworthy answer first; alternatives are secondary.
2. Riding time and total journey time are equals: showing either alone misleads.
   Compare arrival times, because a later train can be shorter yet arrive later.
3. Trust is earned per train leg: say whether the bike is allowed, why, and from
   which source. Never blur unconfirmed into allowed.
4. When the rules block a trip, show a way forward: an earlier or later legal
   train, or riding all the way. Never a dead end.
5. Rank by the rider's preference, never by which mode "wins".
