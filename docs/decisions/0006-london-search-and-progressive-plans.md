# ADR 0006: London only, a place provider chain, and progressive plans

- **Status:** Accepted
- **Date:** 2026-11-06

## Context

Phone use showed three problems. Search missed named buildings. Plans blocked on
every train query, so a rider saw only a spinner, and one slow pair could hold up
the whole answer. Cutline also had no stated edge: a rider going to Manchester just
takes a train, so planning beyond London adds cost and adds nothing.

## Decision

**Coverage.** Search and routing are limited to Greater London, the bounding box
`LONDON` in `engine/cutline/adapters/places.py`. `resolve_location` and
`/v1/plan/start` refuse anything outside it with a clear message.

**Place search.** One search call runs a provider chain, all bounded to London:

1. Google Places (New) autocomplete and details, when `GOOGLE_MAPS_API_KEY` is set.
   Results carry a `place_id`, and coordinates are fetched on selection through
   `resolve_place`, with a session token for billing. Google results are not cached.
2. Photon, Komoot's open-source OSM geocoder, as a fallback. The public server is a
   fair-use service, not production infrastructure.
3. postcodes.io and the TfL station index.

Google is needed for building and business names (a small office's name is often not in Photon).
Komoot built Photon; Citymapper's SDK docs show a Google Places provider, and its
internal geocoder is not public. Self-hosting Photon on the Mac mini is the way off
the public server if Google is not used.

**Progressive plans.** `Planner` is split into `prepare`, `fetch_pair`, `ingest`,
`finish` and `snapshot`. `/v1/plan/start` answers at once with the ride-only option,
and `/v1/plan/job/{id}` returns the plan so far with progress. A job stops at 35
seconds and keeps what it has. The same flow is available as the ops
`start_journey_plan` and `journey_plan_progress`.

**The answer must not depend on timing.** Pairs finish in any order, and duplicate
station records (rail and Tube Kew Gardens) can reach one train from two pairs, so
`ingest` keeps the better candidate whichever came first.

**Times the rider sees.** Plans publish whole minutes, and `duration_min` always
equals the difference between the leave and arrive shown (`shown_span`). With a
train, leave rounds down and arrive rounds up. A ride has no timetable to meet, so
its total is the ride time. `fastest` ranks on these shown values.

## Consequences

- Without a Google key, search falls back to Photon and building names may not be
  found. The key was added and tested against the live service on 2026-11-06.
- Google Places is billed per use, and its terms limit caching.
- Arrival can read up to a minute later than the exact estimate. That is the safe
  direction.
- Jobs live in memory for 15 minutes, so restarting the API loses a running plan and
  the app reports it needs a retry.
