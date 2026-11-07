# Phase 4 technical spike report

**Date:** 2026-11-02
**Decision:** Spike complete. **Conditional pass** to Phase 5 (MVP); conditions below.
**Code:** [`engine/`](../engine/) · **Design:** [routing design](routing-design.md) ·
**Full output:** [scenario results](../engine/results/scenarios.md),
[pace 1.2 sensitivity](../engine/results/scenarios-pace-1.2.md)

## What was built

A working end-to-end planner for London that, given origin, destination, time
and bike class:

1. routes the cycle-only baseline on today's OSM data (self-hosted GraphHopper);
2. finds stations within 20 cycling minutes of each end;
3. fetches concrete scheduled rail departures for the most promising station
   pairs (TfL Journey Planner, rail modes only);
4. evaluates every train leg and interchange against a 32-rule (+5 interchange bans), source-dated
   rule pack covering Overground, Elizabeth line, DLR, part of the Tube,
   Thameslink and Great Northern;
5. ranks legal hybrids against cycling, lists withheld options with reasons,
   and shows the earliest legal option when a peak window blocks the corridor;
6. runs TfL's own "take bike on transport" planner and re-checks its answers
   with Cutline's rules.

All 39 offline tests pass, including the 17-case validation suite from the
research phase.

## Results: the motivating journey (Holloway → Hackney)

Cycle-only: 6.4 km, **21 min** (GraphHopper) / 24 min (TfL's estimate).

| Scenario | Best legal hybrid | Verdict | What happened |
| --- | --- | --- | --- |
| H1 Wed 11:00 | 28 min: ride 7 min to Caledonian Rd & Barnsbury (or 9 min to Highbury & Islington), Mildmay to Hackney Central | Cycle | Hybrid is legal but slower: 5 min of station time plus ~5 min of waiting cancel out the 6-min train ride. Great Northern options via Drayton Park are withheld (no bikes between Drayton Park and Moorgate, at any time). |
| H2 Wed 08:15 | none before 09:30 | Cycle | Mildmay 08:25/08:28/08:30 withheld (07:30–09:30). Earliest legal train is 09:31. |
| H3 Wed 17:30 | none before 19:00 | Cycle | **TfL's planner offered Mildmay 18:32, 18:41, 18:46. All three are inside TfL's own published 16:00–19:00 Overground ban.** |
| H4 Sat 08:15 | 27 min | Cycle | Weekend: no window, hybrid legal, still slower. |
| H5 Wed 09:15 | 27 min (09:31 train) | Cycle | 09:2x trains overlap the window and are withheld. The boundary flips at 09:30. |
| H6 e-bike | none | Cycle | No TfL rail line permits a non-folding e-bike. TfL's planner can't take a bike class and offered 3 hybrids. |
| H7 Mon 28 Dec (bank holiday) | none | Cycle | Rules would allow it, but TfL Journey Planner returned HTTP 500 for that date (horizon/holiday timetable). Cutline invented nothing and said so. |

**Answer for Holloway → Hackney:** cycling wins at every time we tried. The
Overground hop is too short to repay getting a bike in and out of two stations.
Riding further, e.g. to Stratford, or riding slower makes the hybrid
competitive (see below).

## Other journeys

| Scenario | Cycle | Best legal hybrid | Verdict |
| --- | --- | --- | --- |
| S1 Holloway → Stratford, Wed 11:00 | 36 min | 37 min (Mildmay to Hackney Wick) | Cycle at GraphHopper pace; **hybrid at 1.2× pace** (43 vs 38 min) |
| R1 Holloway → Richmond, Sat 10:00 | 71 min | **65 min**, Mildmay direct from Caledonian Rd to Richmond | **Hybrid** (86 vs 66 min at 1.2× pace) |
| R2 same, Wed 08:15 | 71 min | none legal in peak | Cycle |
| T1 Holloway → Herne Hill, Wed 11:00 | 46 min | 53 min, Thameslink Kentish Town → Herne Hill (space not guaranteed) | Cycle |
| T2 same, Wed 08:15 | 46 min | none: Thameslink passes central London 08:37–09:04 | Cycle |
| M1 Holloway → Mill Hill, Wed 17:30 | 50 min | none confirmable | Cycle. Thameslink 17:53 is withheld as `unknown` because its central-London time isn't in the source. TfL's planner offered PM-peak Mildmay legs. |
| W1 Liverpool St → Walthamstow, Wed 08:00 | 37 min | **33 min**, Weaver 08:16 (counter-peak exception) | **Hybrid**. TfL's planner missed this and offered a 51-min District-line detour. |
| W2 Walthamstow → Liverpool St, Wed 08:00 | 38 min | none: peak direction | Cycle |

## Approaches compared

| | A. Cutline orchestrator | B. TfL planner (bike on transport) | C. OpenTripPlanner |
| --- | --- | --- | --- |
| Status | Built | Run on all 15 scenarios | Not built (needs rail GTFS from NR CIF, i.e. RDM credentials) |
| Correctness vs published rules | 0 violations by construction; 39 tests | **5 offers that break published rules** (H3, M1: Overground in the 16:00–19:00 ban) + 3 e-bike offers it can't evaluate; missed a legal counter-peak option (W1) | Trip-level `bikes_allowed` can't express on-train windows, anchors or sections; would need Cutline as a post-filter |
| Explanation and provenance | Per leg: rule, source URL, checked date, event time | None | Itinerary only |
| Speed | 11–30 s cold, <0.2 s cached (bounded by ~10 planner calls) | 1–3 s | Sub-second after graph build |
| Cost to run | GraphHopper server + rule upkeep | Free (rate-limited) | JVM, GTFS pipeline, rebuilds |

**Recommendation:** keep A as the engine and the eligibility authority. B is a
useful regression comparator but unsafe as an authority. Revisit C as a fast
candidate generator once National Rail schedule data is available, with A's
evaluator as a mandatory post-filter.

## Measured limits and open issues

1. **Cycle-time calibration matters more than expected.** GraphHopper's stock
   bike profile is 8–19% faster than TfL's cycle estimates on all six
   origin/destination pairs (21.5 vs 24, 36 vs 40, 71 vs 83, 46 vs 56, 50 vs
   60, 37 vs 40 min). It ignores signals and junction delay. A 1.2× pace factor
   flips S1. The MVP needs a calibrated profile or per-rider pace.
2. **Station traversal is a guess.** Every station gets 3 min in and 2 min out.
   Real values (stairs, lifts, gate lines, platform changes at Highbury &
   Islington) decide close calls like H1. Needs a surveyed station-access table.
3. **Timetable source.** Journey Planner gives concrete departures without a
   train UID or intermediate times. That forces `unknown` for Thameslink
   outbound in the PM peak and for Weaver mid-branch counter-peak boardings. It
   also fails beyond its horizon (28 Dec). The NR schedule (CIF) from RDM fixes
   both.
4. **Latency.** About 1–2 s per planner call, ~10 calls per search. Fine for a
   spike; an app needs a local timetable and router.
5. **Rule coverage.** Tube sections for Bakerloo, Central, Northern and
   Piccadilly are recorded as `gap`. National Rail beyond Thameslink and Great
   Northern is `unknown` (e.g. Greater Anglia, SWR, Southeastern appeared in
   searches and were withheld). "Central London station" for Thameslink is our
   interpretation.
6. **No live overlay.** Planned service only. Darwin/TfL status overlays are
   still to be designed in.

## Phase 2 conditions and Phase 4 → 5 gate

| Condition | Status |
| --- | --- |
| Credentialed rail-feed access (RDM: CIF schedule, Darwin) | **Not met.** Blocked on free registration. Spike used keyless TfL data. |
| Reliable identifier joins | **Partly met.** NaPTAN ids are consistent across TfL StopPoint, Line and Journey Planner, and all rules key on them. Train UID and the NR↔TfL join are untested. |
| London cycle-route benchmark | **Partly met.** Time calibration measured on 6 pairs; route quality and legality not yet inspected. |
| Spike works on the agreed journey | **Met.** |
| Manual steps, staleness, performance, correctness limits documented | **Met** (this report). |

**Gate decision:** conditional pass to Phase 5. Before or early in the MVP:

1. register for Rail Data Marketplace and add a CIF-based timetable adapter;
2. calibrate cycle times against a benchmark set and expose rider pace;
3. survey bike access for the ~30 stations near the pilot area;
4. write an ADR choosing the MVP client stack, hosting, and map tiles/geocoding
   provider (MapLibre + contracted/self-hosted tiles per the feasibility
   report).
