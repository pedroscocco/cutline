# Phase 2 feasibility report

**Decision date:** 2026-08-09  
**Decision:** Conditional pass to Phase 3 (routing design)  
**Scope:** London journeys with a conventional, non-electric, non-folding
bicycle

## Executive decision

Cutline is feasible enough to proceed to routing design, but not yet ready for
a production implementation or a universal London coverage claim.

The Phase 2 gate is satisfied at research level:

- Defensible planned-service sources exist through TfL and National Rail data
  products, with realtime overlays available for disruption and schedule
  changes.
- London's bicycle rules can be encoded in a conservative, versioned rule
  model and evaluated against concrete trips, station events and interchanges.
- A viable cycle-routing path exists using OpenStreetMap data and an
  open-source engine. A legally credible map path exists with MapLibre and
  contracted or self-hosted tiles and geocoding.
- OpenTripPlanner demonstrates genuine bike-on-transit prior art and is the
  leading multimodal engine to evaluate, but standard GTFS bicycle fields are
  not expressive enough to be Cutline's eligibility authority.

The pass is conditional because three claims still need executable proof
before Phase 4: credentialed rail-feed access and terms, reliable identifier
joins, and acceptable London cycle-route quality. These are explicit design
and spike acceptance criteria, not reasons to repeat the research phase.

## What the evidence establishes

### Bicycle eligibility

TfL and National Rail rules are predominantly authoritative prose and PDFs,
not a complete public rules feed. They vary by bicycle class, operator, service
brand, line section, direction, boarding/alighting/pass event, anchor station,
local time, weekday or public holiday, reservation, train type, replacement
mode and staff discretion.

National Rail's licensed RTJP interface documents useful structured cycle
policy fields. It is a promising comparison and update source, but current
coverage, access, cost and preservation of prose exceptions require a
credentialed test. CIF's bicycle-reservation marker is useful but is not a
general permission field.

The initial supported decision space must therefore be four-valued:

- `allowed`
- `not_allowed`
- `unknown`
- `allowed_but_not_guaranteed`

Unknown must never silently become allowed. Every answer must retain the
matched source, check/effective dates and an explanation tied to the actual
event, such as a train's scheduled arrival at an anchor station.

### Timetables, topology and live data

TfL's timetable, Journey Planner, Unified API and stop data provide a plausible
TfL service/topology path. Network Rail Schedule data provides planned rail
services; National Rail Darwin adds predictions, platforms, cancellations and
short-notice changes. NaPTAN and publisher identifiers can help link stations,
but name matching is not acceptable as the primary join.

No live feed makes a static permission decision automatically safe. A
replacement bus, operator/service change, lift outage or unstructured alert
can invalidate or weaken an otherwise legal plan. The design must preserve the
planned answer, then apply a traceable operational overlay.

### Maps and cycle routing

The preferred controllable foundation is:

```text
OSM extract -> GraphHopper cycle legs -> Cutline composition and eligibility
           -> OSM-derived tiles/MapLibre display
```

GraphHopper is the first self-hosted cycle-leg candidate. CycleStreets is the
UK-focused hosted quality comparator, and Valhalla is the second self-hosted
candidate. Provider choice remains subject to a fixed London route corpus.

OpenStreetMap's ODbL permits the proposed path when attribution, database
boundaries and share-alike obligations are handled deliberately. Public OSMF
tile and Nominatim endpoints are not production infrastructure; Cutline must
contract for or operate those services.

Google can calculate bicycle and transit routes, but its caching, derivation
and map-display constraints make it a poor multi-source foundation. It should
remain a separately displayed comparator unless written terms confirm the
exact composition, ranking, retention and display flow.

### Prior art and routing approach

OpenTripPlanner's `BIKE` mode explicitly covers taking a bicycle onto transit.
That validates the overall routing concept but not London eligibility: GTFS
only provides a coarse trip-level `bikes_allowed` value, and GTFS-Realtime has
no bicycle-permission update. NeTEx/Transmodel has richer cycle and
journey-part vocabulary, but schema capability does not prove populated UK
feeds or lossless engine import.

Phase 3 should design a bounded, rule-first station-pair orchestrator with
replaceable adapters:

1. cycle router for baseline and access/egress legs;
2. timetable source that retains concrete service identity and calling events;
3. eligibility service for every transit leg and station traversal;
4. ranker for riding, waiting, carrying, transfers, reservation burden,
   fragility and uncertainty; and
5. decision trace that supports a short rider-facing explanation.

This bounded search becomes the eligibility oracle for an OpenTripPlanner
comparison. It must not grow into a home-built general journey planner.

## Gate assessment

| Phase 2 gate requirement | Assessment | Evidence / remaining proof |
| --- | --- | --- |
| Defensible timetable/service data source | Conditional pass | TfL and National Rail products are documented. Prove current credentials, licences, product endpoints and sample retrieval before Phase 4. |
| Plausible bicycle-rule encoding | Pass | A provenance-bearing rule model and evaluation dimensions are defined. Manual maintenance and conservative unknown handling are required. |
| Viable cycle-routing path | Conditional pass | GraphHopper/OSM is viable; CycleStreets and Valhalla are comparators. Complete the London corpus before selection. |
| Legally/operationally credible map path | Conditional pass | OSM/MapLibre with contracted or self-hosted tiles/geocoding is credible. Confirm exact providers, attribution and ODbL boundary. |
| Unknown/manual gaps recorded | Pass | Operator gaps, source conflicts, capacity discretion, reservations, station access and live exceptions are explicit. |

## Phase 3 constraints and decisions to make

Phase 3 must produce a data model and compare the bounded search with proper
multimodal routing. It should not select a UI framework, hosting platform or
production vendor yet.

Required design decisions:

- rule precedence, conflict resolution and expiry/review policy;
- stable identity crosswalk among TfL, CRS, TIPLOC, NaPTAN and engine IDs;
- planned-versus-live itinerary representation;
- bicycle class, reservation and capacity state boundaries;
- station traversal model separate from legal train carriage;
- candidate-station bounds, transfer limit and ranking penalties;
- provider adapter contracts and provenance carried through results; and
- one spike journey plus a small set of negative/boundary controls.

Use the 17-case validation suite in the prior-art report as the eligibility
oracle. Before Phase 4, the selected test must show that every prohibited
fixture is rejected, every recommended transit leg has non-unknown provenance,
time/direction boundaries flip correctly, and ambiguous service-to-rule joins
are withheld.

## Consolidated risk register

| Risk | Severity | Required control |
| --- | --- | --- |
| Missing or stale rule treated as permission | Critical | Closed-world initial coverage; source dates, expiry and review; unknown routes withheld. |
| Service cannot be joined to governing rule | Critical | Preserve native identifiers and versioned crosswalks; never rely primarily on names. |
| Specific exception loses to broad operator rule | Critical | Deterministic precedence and full matched-rule trace; fixture every exception. |
| Credentialed feed differs from public documentation | High | Retrieve representative TfL, Schedule, Darwin and RTJP records and retain accepted terms. |
| Realtime replacement or cancellation leaves route valid | High | Re-evaluate mode and all legs after operational overlays. |
| Permission is presented as guaranteed capacity | High | Keep `allowed_but_not_guaranteed`; show reservation and staff-discretion warnings. |
| Permitted station is impractical with a bicycle | High | Separate station traversal from carriage; include explicit overrides and carrying cost. |
| OSM-derived route is illegal or unpleasant | High | Fixed London benchmark, graph timestamp, route inspection and feedback path. |
| Licence or display terms prevent composition | High | Keep source databases separate; contract review before choosing hosted content. |
| Candidate calls make latency/cost explode | Medium | Cheap bounds, batching/matrices where semantically safe, concurrency caps and licence-compliant caching. |

## Detailed evidence

- [Bicycle carriage and transit data](research/bike-carriage-and-transit-data.md)
- [Maps and cycle routing](research/maps-and-cycle-routing.md)
- [Prior art, standards, and validation](research/prior-art-standards-validation.md)

These notes contain direct primary-source links, research dates, detailed
operator/provider comparisons, gaps and proposed tests. They are the audit
trail for this decision; this report is the synthesis.

