# Phase 3 routing design

**Status:** Accepted for the Phase 4 spike (2026-11-02)
**Inputs:** [product brief](product-brief.md), [feasibility report](feasibility-report.md),
[research notes](research/)
**Implemented by:** [`engine/`](../engine/) (see [spike report](spike-report.md))

> **Update 2026-11-03 (ADR 0003):** ranking now follows a rider preference
> (`least_cycling`, `fastest`, `fewest_changes`, `balanced`) with an optional
> total-cycling cap. Planning is best effort. Missing timetables are estimated
> from the same weekday's service, and missing anchor times get a distance-based
> *best guess*. Both are labelled and ranked below confirmed options. Definite
> `not_allowed` legs are never shown as options. Tube permitted sections are
> now fully transcribed (closed list). The text below describes the spike
> baseline; §5 ranking is superseded by `engine/cutline/search.py`.

## 1. Decision summary

Start with a **bounded, rule-first station-pair orchestrator** (approach A),
not a general multimodal engine. It composes four independent adapters (cycle
router, station topology, timetable, rule pack) and treats Cutline's own
eligibility evaluator as the only authority on whether a bicycle may be carried.
TfL's Journey Planner is used as a comparator, never as the authority.
OpenTripPlanner stays the leading candidate for a later candidate generator, but
it is blocked until a whole-network rail schedule (National Rail CIF via Rail
Data Marketplace) is available. See [ADR 0002](decisions/0002-spike-routing-approach.md).

## 2. Data model

All types live in `engine/cutline/model.py`. Native identifiers are carried
everywhere; names are display-only.

| Entity | Key fields | Notes |
| --- | --- | --- |
| `Stop` | NaPTAN/TfL id (`910G…` rail, `940G…` Underground/DLR), name, lat/lon | Identity is the id; coordinates only drive geometry and direction inference. |
| `CycleLeg` | distance, duration, geometry, `Provenance` (engine, version, OSM data date, licence) | Duration may be scaled by a rider pace factor. |
| `TransitLeg` | mode, line id, direction text, board/alight `Stop`, ordered calling `stops`, depart/arrive (Europe/London aware), `service_ref`, `Provenance`, `disrupted` | `service_ref` is null when the source has no train UID. That is a known gap with TfL Journey Planner. |
| `StationStep` | station, kind (`enter`/`exit`/`interchange`/`wait`), minutes, note | Station traversal is **separate from legal carriage**. It adds time and caveats and never makes a leg legal. |
| `Rule` (JSON) | id, kind, scope (modes, lines, bike classes, section), window, anchor, overrides, source, interpretation | See §3. |
| `RuleOutcome` | rule id, effect, result (`applies`/`does_not_apply`/`indeterminate`/`not_in_scope`/`overridden`), reason, source URL, checked date | One per evaluated rule, kept as the decision trace. |
| `Eligibility` | four-valued `Decision`, summary, trace | |
| `Candidate` | kind, depart, arrive, leave-by, legs, decision, explanation, generalized cost, time breakdown, rejected reasons | Rejected candidates are kept so the rider can see why a faster option is missing. |

`Decision` is four-valued: `allowed`, `allowed_but_not_guaranteed`, `unknown`,
`not_allowed`. Combining decisions takes the worst one: a journey is no better
than its weakest leg or interchange. Only the first two are ever recommended.

### Provenance rules

- Every rule cites a source record with publisher, URL and **checked date**.
- Every interpretation of ambiguous wording is written on the rule
  (`interpretation`) and shown in the trace. Example: Thameslink's undefined
  "central London station".
- Every timetable-derived leg keeps the request URL (credentials redacted),
  retrieval time and native board/alight ids.
- Every cycle leg keeps engine version, OSM extract and data timestamp, and the
  ODbL attribution.

## 3. Rule pack and evaluator

The rule pack (`engine/cutline/rules.json`) is versioned data, separate from code.

**Rule kinds**

| Kind | Meaning |
| --- | --- |
| `permit` | Base permission for a scope. **Required** (closed world): a leg with no matching permit is `unknown`. May set `capacity_not_guaranteed`. |
| `ban` | Absolute prohibition in scope, e.g. DLR to/from Bank, Great Northern Drayton Park–Moorgate, e-bikes on TfL rail, unlisted Tube lines. |
| `restrict` | Time-window prohibition anchored to an event. |
| `exception` | Lifts named `restrict` rules when it *definitely* applies, e.g. Weaver counter-peak or Thameslink Bedford–Luton. |
| `gap` | Explicitly records an untranscribed area so the result is `unknown` with a precise reason. |

**Precedence:** ban > (restrict unless overridden by an exception that applies)
> permit. An exception that only *might* apply leaves the leg `unknown`, not
`allowed`.

**Anchors and time intervals.** Published rules refer to different events, so
each `restrict`/`exception` names its anchor:

- `on_train`: the rider's time on the train, `[board, alight]`, optionally
  limited to a section (e.g. Elizabeth line Paddington–Abbey Wood). Any overlap
  with the window restricts.
- `station_event`: the train's arrival at, or departure from, an anchor station
  set (e.g. "arriving at Liverpool Street", "timed to pass through central
  London"), optionally limited to a branch. Direction comes from the stop order
  when the anchor is in the rider's leg. Otherwise it comes from distance to the
  anchor.

The evaluator turns the event into an interval:

| Situation | Event interval |
| --- | --- |
| Anchor is the board or alight stop | exact time |
| Anchor is an intermediate call | `[board, alight]` (source has no call times) |
| Train reaches the anchor after the rider alights | `[alight, end of day]` |
| Train left the anchor before the rider boarded | `[start of day, board]` |

The rule applies if the interval is inside the window and does not apply if it
is disjoint. Otherwise the result is **indeterminate**, and the leg is withheld
as `unknown` with an explanation that the train's full timetable is needed. This
is how the design satisfies "ambiguous service-to-rule joins are withheld".

**Calendar:** "restricted day" = Monday–Friday excluding England & Wales public
holidays from `gov.uk/bank-holidays.json`. Windows are half-open `[from, to)` in
Europe/London local time.

**Interchanges** are evaluated separately from legs. For example, TfL's ban on
changing from the Elizabeth line to named Tube lines at TCR, Bond Street,
Paddington, Liverpool Street and Stratford.

**Bike classes:** `conventional` and `ebike` (non-folding). Folded bikes, cargo
bikes, tandems and adapted cycles are out of scope and evaluate to `unknown`.

**Initial coverage (closed world):** London Overground (all six lines, incl.
Weaver counter-peak), Elizabeth line (branches, core, interchange bans), DLR
(incl. Bank), Tube (Circle, District, H&C, Metropolitan anywhere; Jubilee
Stratford–Canning Town and Finchley Road–Stanmore; Victoria and Waterloo & City
banned; Bakerloo, Central, Northern and Piccadilly sections recorded as `gap`),
Thameslink, Great Northern. Every other operator is `unknown`.

**Maintenance:** each source has a `checked` date. Before production, rules need
an expiry/review policy (proposal: re-check monthly and on any operator
timetable change date, and fail closed to `unknown` when a source is more than
90 days past its check).

## 4. Adapter boundaries

```text
             +------------------+     +--------------------+
 origin,     | Cycle router     |     | Station topology   |
 dest, time  | (GraphHopper)    |     | (TfL Line/StopPts) |
 bike class  +--------+---------+     +---------+----------+
      |               |                         |
      v               v                         v
 +----------------------------------------------------------+
 | Orchestrator (search.py): baseline, candidate stations,  |
 | pair pruning, compose, rank, explain                     |
 +----------+-------------------------------+---------------+
            |                               |
            v                               v
 +---------------------+         +-----------------------------+
 | Timetable adapter   |         | Eligibility evaluator       |
 | (TfL Journey Planner|         | + versioned rule pack       |
 |  rail-only, for now)|         | + calendar (gov.uk)         |
 +---------------------+         +-----------------------------+
            ^ since ADR 0010: local NR schedule + TfL Tube timetables;
              TfL's planner is the backup and the comparator
```

| Adapter | Contract | Spike implementation | Replaceable by |
| --- | --- | --- | --- |
| Cycle | `cycle(a,b) -> CycleLeg?`, one-to-many | Self-hosted GraphHopper 11.1, stock `bike` profile, Geofabrik Greater London extract | Valhalla, CycleStreets (comparator), tuned GH profile |
| Stations | `stations_near(point, radius)` with modes and lines | Index built from TfL `Line/Mode/*` + `Line/{id}/StopPoints` | NaPTAN plus a curated station-access table |
| Timetable | `find_journeys(day, ready, dests)` over the day's trains; `rail_journeys(board, alight, t)` as backup | Local: Network Rail schedule (RDM) + TfL Tube/DLR typical timetables ([ADR 0010](decisions/0010-local-timetable-layers.md)). Backup: TfL Journey Planner | Darwin push port, OTP |
| Rules | `evaluate(leg, bike)`, `evaluate_interchange(a,b,bike)` | JSON pack + interval evaluator | Same contract with an RTJP cycle-policy cross-check |
| Comparator | `tfl_bike_journeys(o,d,t)` | TfL Journey Planner `cyclePreference=TakeOnTransport` | Google/Citymapper (display only, per licence) |

A failing adapter returns "no data". It never returns a guess. A timetable
failure yields no hybrid for that pair and a visible note.

## 5. Candidate generation and ranking

1. **Baseline:** cycle origin→destination.
2. **End stations:** crow-fly prefilter (4.5 km) from the station index, then
   exact cycle time; keep those within `max_access_min` (20 min). Drop stations
   none of whose lines could ever be permitted for this bike class
   (eligibility-aware generation, a cheap lower bound only).
3. **Pair pruning:** lower bound = access + entry + crow-fly/45 km/h + exit +
   egress. Keep pairs whose bound beats the baseline and query `max_pairs` (18):
   a third each for one-train pairs (both stations on a line that may take the
   bike there), the lowest bound, and the least cycling. Without the one-train
   share, near stations with no useful line can use the whole budget first.
4. **Timetable:** for each pair, departures after `t0 + access + entry`, at most
   one change. Walking appears only inside interchanges (≤10 min).
5. **Evaluate** every leg and interchange; combine by worst. Keep rejected
   candidates and their reasons.
6. **Rank** recommendable candidates by generalized cost = door-to-door minutes
   + 4 min per change + 2 min if `allowed_but_not_guaranteed`. Recommend the
   hybrid only if it beats cycling by at least 3 min of generalized cost.
7. **Blocked corridor:** if the best pairs were blocked by a time window, re-query
   at the window's end and show the earliest legal option. This lets the rider
   choose between waiting and riding.

Defaults: station entry 3 min, exit 2 min (unsurveyed). All parameters are in
`SearchParams`.

## 6. Complexity and cost

Let *O* and *D* be stations within the access radius (London: 15–65 each).

- Cycle routing: O + D + 1 one-to-many calls, about 1 ms each on a local CH graph.
- Pairs: O×D (up to ~4,000) lower bounds, computed in memory.
- Timetable: ≤ `max_pairs` + 2 retry calls. This **dominates latency**: 1–2 s
  per TfL Journey Planner call, so 11–30 s cold and <0.2 s cached.
- Rule evaluation is microseconds per leg.

Since [ADR 0010](decisions/0010-local-timetable-layers.md) the timetable is local:
every nearby station pair is searched at once from the day's trains, with no
timetable calls, in 0.1–1 s. The pair budget above now only applies to pairs the
local timetable does not cover (none, when both stores are loaded).

## 7. Failure modes and controls

| Failure | Control in design | Spike status |
| --- | --- | --- |
| Missing rule becomes permission | Closed-world permits; `gap` rules; tests | Implemented, tested |
| Broad rule beats specific exception | Explicit `overrides`; trace shows `overridden` | Implemented, tested (Weaver, Bedford–Luton) |
| Exception applied without proof | Indeterminate exception leaves `unknown` | Implemented, tested |
| Anchor time unknown | Interval logic → `unknown` | Implemented; frequent for Thameslink outbound in the PM peak and Weaver mid-branch boardings |
| Timetable source down or beyond horizon | Adapter returns `None`; no hybrid invented | Observed for 28 Dec 2026 (planner 500s) |
| Wrong day type or time zone | gov.uk holidays, aware datetimes, half-open windows | Tested at the 09:30, 16:00 and 19:00 boundaries |
| Interchange forbidden while legs legal | Separate interchange rules | Elizabeth line → Tube tested |
| Station impractical with bike | Separate `StationStep`; unsurveyed defaults | **Open:** no station access data yet |
| Cycle time optimistic | Pace factor; benchmark | **Open:** GraphHopper is 8–19% faster than TfL's cycle estimates |
| Live disruption or replacement bus | `disrupted` flag captured; replacement modes have no permit | **Partial:** Darwin and TfL live trains for the top three options leaving within the hour; cancelled trains move to not possible |
| Capacity treated as guarantee | `allowed_but_not_guaranteed` + penalty + wording | Implemented for National Rail operators |
| Comparator trusted blindly | Comparator legs re-evaluated by Cutline | Implemented; TfL's planner offered PM-peak Overground legs |

## 8. Naive orchestrator vs OpenTripPlanner (and TfL's planner)

| | A. Cutline orchestrator (built) | B. TfL Journey Planner, bike on transport (run as comparator) | C. OpenTripPlanner (not built) |
| --- | --- | --- | --- |
| Rule authority | Own rule pack, full trace | Opaque; no bike-class input; **offered evening-peak Overground legs that TfL's published rule forbids** (H3, M1) and missed the Weaver counter-peak exception (W1) | GTFS `bikes_allowed` is per trip, so it can't express on-train time windows, anchors or sections. Needs a Cutline post-filter. |
| Explanations and provenance | Per-leg rule, source, checked date, event time | None | Engine itinerary only |
| Coverage | Any station pair TfL plans | London TfL plus NR | Whatever GTFS you load; London rail GTFS needs NR CIF → GTFS |
| Cycle legs | Own router (tunable, ODbL) | TfL's (more conservative times) | Own OSM graph (good) |
| Latency | 11–30 s cold (planner-bound) | 1–3 s | Sub-second after a multi-minute graph build |
| Optimality | Bounded: top-N pairs, ≤1 change | Unknown | True multimodal search, but forbidden-but-fast options can crowd out legal ones unless rules are compiled in |
| Data access today | Works keyless | Works keyless | **Blocked:** needs RDM credentials for the NR schedule |
| Ops cost | GH server (~2 GB RAM for London) + rule upkeep | None (rate limits, terms) | JVM server, GTFS pipeline, graph rebuilds |

**Recommendation:** keep A as the system of record for eligibility and
explanations. Use B only as a regression comparator. Revisit C as a candidate
generator once a whole-network rail schedule is available, with Cutline's
evaluator as a mandatory post-filter and conservative per-trip `bikes_allowed`
compiled from the rule pack.

## 9. Spike journey and acceptance criteria

**Agreed journey:** Holloway (Nag's Head, 51.5560,−0.1176) → Hackney (Mare
Street, 51.5450,−0.0553), with 14 further scenarios covering peak and off-peak
times, weekend, bank holiday, e-bike, Overground counter-peak, Thameslink and
long cross-London trips (`engine/scenarios.json`).

| # | Criterion | Measure | Result |
| --- | --- | --- | --- |
| 1 | Cycle-only baseline from real OSM data | Baseline present with engine/OSM provenance for all scenarios | Pass (15/15) |
| 2 | At least one hybrid generated from real timetable data and evaluated | Off-peak H1 produces ≥1 evaluated Mildmay hybrid with source citation | Pass |
| 3 | Every prohibited fixture rejected | Rule tests for the 17-case validation suite | Pass (39 tests) |
| 4 | Every recommended leg has non-unknown provenance | Asserted in every rule test; `unknown` never in `hybrids` | Pass |
| 5 | Time and direction boundaries flip correctly | 09:30, 16:00 and 19:00 boundaries; Weaver and Elizabeth direction pairs | Pass |
| 6 | Ambiguous joins withheld | Weaver mid-branch, Thameslink PM outbound → `unknown` | Pass |
| 7 | No invented service when data is missing | Timetable failure → no hybrid, visible note | Pass (H7, tests) |
| 8 | Explains comparison and provenance | Markdown report per scenario | Pass ([results](../engine/results/scenarios.md)) |
| 9 | Performance recorded | Cold and warm timings, call counts | Recorded: cold 11–30 s, warm <0.2 s |
