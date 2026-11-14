# Phased plan

The phases are sequential research and delivery gates. A later phase should not
silently assume questions assigned to an earlier phase have been answered.

## 1. Foundation

**Status:** Complete (2026-08-09).

Create the repository, product brief, hypotheses, research questions, phased
plan, and first commit.

**Outcome:** a shared, versioned statement of the problem, scope, assumptions,
unknowns, and work sequence, with no premature technology commitment.

**Gate to Phase 2:** all foundation artifacts exist, faithfully capture the
bike-on-transit concept, and are committed on the main branch.

## 2. Feasibility research

**Status:** Complete; conditional gate pass (2026-08-09). See the
[feasibility report](feasibility-report.md). Credentialed feed access,
identifier joins, and the London cycle-route benchmark remain acceptance
conditions before Phase 4.

Research current bike-carriage rules and data availability across TfL and
National Rail; Google/OSM and routing-provider licensing/API constraints; and
prior art and open-source engines.

**Outcome:** an evidence-backed feasibility report with source links, dates,
coverage gaps, licensing constraints, provider comparisons, prior-art findings,
and a risk register. It should distinguish published human-readable rules from
machine-readable data.

**Gate to Phase 3:** demonstrate a defensible source for timetable/service data,
a plausible way to encode relevant bicycle restrictions, at least one viable
cycle-routing path, and a legally/operationally credible map-data path. Explicitly
record unknown or manually maintained rule gaps.

## 3. Routing design

**Status:** Complete (2026-11-02). See the [routing design](routing-design.md)
and [ADR 0002](decisions/0002-spike-routing-approach.md).

Turn the findings into a data model and compare a simple station-pair algorithm
with proper multimodal routing.

**Outcome:** a routing design that represents bicycle eligibility and provenance,
defines candidate generation and ranking, estimates complexity and failure
modes, and recommends whether to begin naive or with a multimodal engine.

**Gate to Phase 4:** select a spike-sized routing approach and test case; define
its inputs, expected output, validity checks, and measurable acceptance criteria.
Any technology choices must now be justified by Phase 2 evidence.

## 4. Technical spike

**Status:** Complete; conditional gate pass (2026-11-02). See the
[spike report](spike-report.md). Conditions carried into Phase 5: Rail Data
Marketplace schedule access, cycle-time calibration, surveyed station access,
and an MVP stack/hosting/map-provider decision record.

Prove one London journey end-to-end using real cycle, timetable, and restriction
data.

**Outcome:** a reproducible vertical proof that calculates a cycle-only baseline,
generates at least one hybrid candidate, evaluates its bike-carriage eligibility,
and explains the comparison and source provenance.

**Gate to Phase 5:** the spike works on the agreed journey; known manual steps,
data staleness, performance, and correctness limits are documented; and the
evidence supports a practical MVP architecture and scope.

## 5. MVP

**Status:** In progress (started 2026-11-03). Stack and planning semantics in
[ADR 0003](decisions/0003-mvp-stack.md). Working Android app against the
self-hosted engine; backlog in `AGENTS.md`. London scope, place search and
progressive plans are in [ADR 0006](decisions/0006-london-search-and-progressive-plans.md).
Trains come from a local timetable in layers (Network Rail schedule, TfL Tube
timetables, planned closures, live arrivals), with TfL's planner as a backup
([ADR 0010](decisions/0010-local-timetable-layers.md)). A routing benchmark of
rider-reported trips measures engine changes (`engine/benchmarks/trips.json`).
The cut line design is built in the app; real-device checks of its motion are open.

Build a map UI, route alternatives, explanations, and time-sensitive eligibility.

**Outcome:** a usable London prototype in which a rider enters a journey and time,
sees cycle-only and hybrid alternatives, understands each leg, and sees relevant
bicycle restrictions and uncertainty.

**Gate to Phase 6:** the core flow is deployable to testers; route and rule
provenance is visible; analytics or a structured feedback method exists; and the
prototype passes the agreed functional checks.

## 6. Validation

Test representative journeys and edge cases, then decide what needs production
hardening.

**Outcome:** a validation report covering usefulness, routing correctness,
restriction correctness, data freshness, usability, performance, and operational
risk, followed by a prioritized production-hardening decision.

**Completion gate:** evidence supports a go, revise, or stop decision and makes
the next investment explicit: data partnerships, broader operator coverage,
algorithm work, accessibility, reliability, legal review, and/or production
operations.
