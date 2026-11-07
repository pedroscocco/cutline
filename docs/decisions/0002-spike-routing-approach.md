# ADR 0002: Spike routing approach

- **Status:** Accepted for Phase 4 (spike only; not a production stack choice)
- **Date:** 2026-11-02

## Context

Phase 3 had to choose between a bounded station-pair search and a full
multimodal engine (OpenTripPlanner). The feasibility report requires Cutline's
own eligibility evaluation to be the authority, with provenance and a
four-valued decision.

Probes on 2026-11-02 found:

- TfL's bulk TransXChange timetable feed contains Tube, DLR, tram, river, cable
  car and buses, but **not London Overground or National Rail**.
- `Line/{id}/Timetable` returns empty responses for Overground lines.
- TfL Journey Planner returns concrete Overground and National Rail departures
  with operator, direction, NaPTAN ids and ordered calling points. It returns no
  train UID and no intermediate call times.
- A whole-network rail schedule needs Rail Data Marketplace credentials, which
  we don't have yet.

## Decision

1. Build the spike as **approach A**: a bounded, rule-first station-pair
   orchestrator ([routing design](../routing-design.md)).
2. Use **self-hosted GraphHopper 11.1** with the stock bike profile on the
   Geofabrik Greater London OSM extract for cycle legs.
3. Use **TfL Journey Planner (rail modes only)** as the spike's timetable
   adapter, behind an interface that a schedule-based adapter can replace.
4. Keep the rule pack as versioned JSON data with per-source checked dates.
5. Run **TfL Journey Planner with `cyclePreference=TakeOnTransport`** as a
   comparator whose legs are re-checked by Cutline's rules. Never treat it as
   the authority.
6. Write the spike in Python with no runtime dependencies. This is a throwaway
   choice for speed of iteration, **not** the MVP stack.
7. Defer OpenTripPlanner until a whole-network rail schedule is available.

## Consequences

- The spike runs without any credentials; an optional `TFL_APP_KEY` raises rate limits.
- Searches are slow when cold (11–30 s) because each station pair costs one
  planner call. This is acceptable for a spike, not for an app.
- Rules anchored to a train's time at a station outside the rider's leg can't be
  resolved, so the leg is withheld as `unknown`. RDM schedule data would fix
  this.
- The MVP (Phase 5) must make its own decision record for its client stack,
  hosting, and timetable source.
