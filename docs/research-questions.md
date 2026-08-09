# Research questions

Phase 2 should answer these with current, cited primary sources wherever
possible. Published claims, API capabilities, commercial terms, and inferred
behavior must be clearly separated.

## Bicycle-carriage rules

- Which TfL modes, lines, sections, directions, times, stations, and train types
  permit full-size bicycles? How do Overground, Elizabeth line, Underground, DLR,
  and trams differ?
- Which National Rail operators serve London, including Thameslink, and how do
  their peak rules, reservations, train types, directionality, and exceptions
  differ?
- Are restrictions machine-readable, or only available as web pages, PDFs, and
  prose? Are any rules represented in timetable feeds?
- How are bank holidays, engineering work, special events, disruption, crowding,
  and staff discretion communicated?
- How often do rules change, who is authoritative, and what update/verification
  process would be required?
- How do folding bikes, e-bikes, tandems, cargo bikes, bike trailers, and cycle
  hire alter eligibility?
- Which stations are physically or operationally poor interchange candidates
  because of barriers, stairs, gatelines, lifts, platform access, or station
  bylaws?

## Timetables and transport topology

- What do TfL Unified API/data feeds, Network Rail data, Rail Delivery Group
  datasets, and operator sources provide for schedules, real-time updates,
  calling patterns, station identity, service/operator identity, and disruption?
- Which sources are accessible to an MVP and under what registration,
  attribution, retention, redistribution, and usage conditions?
- Can a specific planned leg be tied reliably to the rule that governs its bike
  carriage, including operator changes and code-shared services?
- How should minimum interchange time, carrying a bike through a station, missed
  services, and frequency-based versus scheduled services be modeled?

## Maps and cycle routing

- Can Google Maps Platform legally and technically support this product? Which
  APIs expose cycling routes, transit itineraries, stations, and map display, and
  what restrictions apply to combining, caching, modifying, or displaying their
  results with non-Google data?
- What would an OpenStreetMap-based route require: tiles, geocoding, graph data,
  updates, attribution, hosting, and compliance with ODbL and tile-provider
  policies?
- Which open-source cycle-routing engines (for example GraphHopper, Valhalla,
  OSRM profiles, OpenTripPlanner, or alternatives found in research) support
  London-quality cycling, multimodal composition, custom restrictions, and
  time-dependent rules?
- How do route quality, elevation, protected infrastructure, traffic stress,
  closures, bike access, and turn costs compare across candidate engines?

## Third-party route providers

- Do Citymapper, Komoot, Google, Mapbox, HERE, Cyclestreets, or other providers
  offer documented APIs that permit the necessary bicycle-leg use case?
- Do their terms allow combining two cycling legs with independently calculated
  transit, storing results, ranking alternatives, and displaying them on the
  chosen basemap?
- Are cycling routes available to third parties at all, at what cost and rate
  limits, and with what geographic and service guarantees?
- Would dependency on a consumer app's undocumented endpoints create an
  unacceptable legal, reliability, or product risk?

## Algorithm and experience

- Is “stations within 20 cycling minutes of each end” a useful starting bound,
  or should candidate selection use distance, service frequency, destination
  direction, line topology, or expected time savings?
- Can the initial search allow transfers, and if so how many before complexity
  and bike-handling burden outweigh likely value?
- How should riding, waiting, boarding, interchange, fare, reliability, effort,
  and number of bike carries be weighted?
- When should the product suppress a technically faster route because it is
  fragile, unpleasant, or barely faster than riding all the way?
- How should the interface explain a rejected route or a route that becomes
  invalid at peak time?

## Prior art and validation

- Which products, academic work, open-source projects, and journey planners have
  modeled “bicycle carried on transit” rather than bike-share or park-and-ride?
- Can OpenTripPlanner's bicycle-and-transit modes or other multimodal models
  express bike-carriage restrictions at the required granularity?
- Are there reusable schemas or standards for bicycle carriage in GTFS,
  GTFS-Realtime, NeTEx, Transmodel, or UK rail data?
- Which London origin/destination/time examples best expose peak-direction,
  cross-operator, interchange, terminal, accessibility, and no-service edge
  cases?
- What result would falsify the core hypotheses or make the data-maintenance
  burden unacceptable?

## Research deliverables

- Source inventory with ownership, freshness, access, terms, and coverage.
- Carriage-rule matrix with exceptions and provenance.
- Map/cycle-routing provider comparison.
- Prior-art and open-source assessment.
- Feasibility recommendation, risks, and explicit gate decision for routing
  design.
