# Maps and cycle routing

- **Research date:** 2026-08-09
- **Scope:** London map data, geocoding, bicycle-leg routing, and the legal and
  operational constraints that affect Cutline's bike -> transit -> bike product.
- **Status:** Phase 2 research; not legal advice and not a provider commitment.

Unless a source says otherwise, all linked material was accessed on 2026-08-09.
Prices and quotas are snapshots, not forecasts. Contractual conclusions should
be confirmed against the terms accepted by the eventual contracting entity.

## Decision summary

Cutline has at least one legally and operationally credible map-data path and
several plausible bicycle-routing paths:

1. **Use OSM as the controllable data foundation for the technical spike.**
   Render with [MapLibre](https://maplibre.org/maplibre-gl-js/docs/) and either a contracted OSM-derived tile provider or a
   deliberately operated tile stack. Use a contracted geocoder or self-host one.
   Do not treat the public OSMF tile or Nominatim servers as production services.
2. **Spike GraphHopper and benchmark it against CycleStreets.** GraphHopper is
   the best first self-hosted cycle-leg candidate: permissive engine licence,
   built-in bicycle profiles, elevation, turn costs, conditional access, and
   inspectable/customisable weighting. CycleStreets is the strongest
   UK-specialist hosted comparator, subject to obtaining commercial API terms.
3. **Keep Valhalla as the second self-hosted candidate.** Its runtime costing,
   bicycle controls, elevation and multimodal/GTFS support are attractive if the
   project moves beyond a station-pair composition service.
4. **Evaluate OpenTripPlanner (OTP) in Phase 3 for whole-journey routing, not as
   the first bicycle-leg service.** It expressly models a traveller taking a
   bicycle onto transit and consumes `bikes_allowed`, but Cutline's London rules
   are more granular than standard GTFS fields and will require an extension or
   pre-filtering layer.
5. **Do not make Google Maps Platform the architectural base.** It can return
   bicycle and transit routes, but its content is opaque and tightly restricted
   for caching, derivation, modification and display with non-Google maps. The
   legality of composing Google bike legs with independently sourced transit,
   rule explanations and ranking should be obtained in writing before relying
   on it. It remains useful as a separately displayed quality comparator.
6. **Do not select on feature lists alone.** No official documentation proves
   "London-quality" cycling. The Phase 4 spike must run a fixed route corpus and
   inspect geometry and manoeuvres, not merely compare duration.

This is enough to satisfy the map/routing portion of the Phase 2 gate, with two
conditions: complete a route-quality benchmark and record the chosen provider's
current contract/attribution position before Phase 4 implementation.

## Google Maps Platform

### What it can technically provide

The current [Routes API reference](https://developers.google.com/maps/documentation/routes/reference/rpc/google.maps.routing.v2)
defines both `BICYCLE` and `TRANSIT` travel modes. A response can include route
geometry, distance, duration, steps and transit details. Bicycle and transit are
separate request modes; this is not an API for Cutline's custom
bike-on-transit eligibility rules. Google's own reference also requires a
warning for displayed walking, bicycling and two-wheeler routes.

Places or Geocoding can resolve user-entered locations and stations, and a
Google map can display the result. None of these products exposes the cycle
costing model, underlying street graph, protected-infrastructure score, or a
hook for Cutline's manually maintained bicycle-carriage rules. A Google transit
itinerary therefore cannot be treated as evidence that a full-size bicycle is
permitted on its services.

### Terms that matter to Cutline

The current [Google Maps Platform Terms](https://cloud.google.com/maps-platform/terms)
prohibit scraping/bulk download; caching unless specifically permitted;
creating content from Google Maps Content; re-creating Google products; using
Google Maps Core Services with or near a non-Google map; and modifying search
result integrity. They also require substantial independent value. Publicly
disclosed comparative testing must include enough information to reproduce it.

The [Routes API policies](https://developers.google.com/maps/documentation/routes/policies)
say that most Routes content may not be cached (place IDs are the stated
exception), that route results displayed on a map must be displayed on a Google
Map, and that Google attribution is required when content is displayed without
a map. The service-specific terms also impose product-specific rules; for
example, [Places content may not be used with a non-Google map](https://cloud.google.com/maps-platform/terms/maps-service-terms).
Terms differ for customers with an EEA billing address, so the contracting
entity and applicable terms must be known even though Cutline's initial
geography is London.

Implications:

- A Google bicycle polyline cannot be placed on an OSM/MapLibre basemap under
  the standard Routes policy.
- Persistent route caching, an offline corpus of Google route results, or using
  Google results to tune an OSM router is not a safe default.
- It is not clear from the public terms whether Cutline may calculate and retain
  a new ranked hybrid itinerary from Google durations plus independent transit
  and carriage-rule content. This is a **written-clarification/legal-review
  gate**, not an engineering assumption.
- A Google-only display path is technically possible, but it would make map,
  geocoding and route content contractually coupled and would reduce Cutline's
  ability to retain explainable, reproducible results.

Google uses pay-as-you-go SKUs and requires billing. Consult the current
[Routes usage and billing page](https://developers.google.com/maps/documentation/routes/usage-and-billing)
and [Maps Platform price list](https://mapsplatform.google.com/pricing/) when a
test request shape is known; field masks and requested features can change the
SKU. A provider-independent cost estimate is premature because Cutline may ask
for many station access/egress legs per user query.

**Assessment:** technically capable of individual legs, but a poor default for
an explainable multi-source routing product. Use only for a separately rendered
benchmark until written terms confirm the intended composition and retention.

## OpenStreetMap legal and operational path

### Data licence and combination

[OpenStreetMap data is available under ODbL 1.0](https://www.openstreetmap.org/copyright).
It permits commercial use, modification and redistribution, with attribution
and share-alike obligations for a publicly used/distributed Derivative
Database. Engine code licences do not replace the OSM data licence.

The OSM Foundation's [licence and legal FAQ](https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ),
[Attribution Guidelines](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines)
and [Produced Work guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline)
provide the practical boundary:

- Displayed maps and ordinary route outputs are generally Produced Works. They
  may use another output licence, but must clearly attribute OpenStreetMap and
  make the ODbL available.
- A modified/enhanced OSM routing database is generally a Derivative Database;
  public use can trigger an obligation to offer that database under ODbL.
- Independently maintained transit schedules and bicycle-carriage rules can be
  kept as separate database components rather than copied into the OSM graph.
  Preserve that separation and document provenance. If external facts are used
  to correct or enhance the OSM street database itself, obtain licence review.
- If an output enables reconstruction of a substantial portion of OSM, calling
  it a route result does not avoid database obligations.

For Cutline, the clean design is: unmodified OSM extract -> reproducible routing
graph; separate transit/rules databases -> composition layer; attributed route
geometry as output. Record the exact OSM extract timestamp and every additional
data source and licence.

### Tiles are a service, not the data licence

The public `tile.openstreetmap.org` endpoint is best-effort and has no SLA. Its
[Tile Usage Policy](https://operations.osmfoundation.org/policies/tiles/)
requires visible attribution, identifiable requests, valid web referrers and
HTTP-compliant caching (or at least seven days); it prohibits bulk download,
prefetch and offline use and warns that access may be blocked. The public
[vector-tile service has similar limits](https://operations.osmfoundation.org/policies/vector/).

Therefore production choices are either:

- contract with an OSM-derived tile provider whose SLA, caching, traffic and
  offline terms match the application; or
- operate a tile pipeline, storage/CDN, style and update process. This buys
  control but also makes freshness, monitoring, abuse protection and capacity
  Cutline's responsibility.

Map tiles do not need to come from the routing engine. A MapLibre client can
render separately sourced OSM-derived tiles and overlay attributed OSM-derived
routes, provided every provider's attribution is shown.

### Geocoding is also separate

The public OSMF [Nominatim Usage Policy](https://operations.osmfoundation.org/policies/nominatim/)
sets an absolute maximum of one request per second per application, requires an
identifying user agent/referrer and attribution, forbids client-side
autocomplete and systematic queries, and warns that commercial access may be
withdrawn. It recommends a switchable endpoint and caching.

That endpoint is acceptable for small, user-triggered development tests, not a
production search box. The viable paths are a contracted Nominatim-compatible
provider or a self-hosted Nominatim/Pelias/Photon service. Whichever is chosen
needs an address/POI coverage test, privacy review, result-retention terms and
an explicit station-identity handoff to the transit dataset.

### Routing graph and updates

Initial data can come from the OSM planet or a reputable regional extract such
as [Geofabrik's Greater London extract](https://download.geofabrik.de/europe/great-britain/england/greater-london.html).
OSM publishes [minute, hour and day replication diffs](https://planet.openstreetmap.org/replication/).
An operated router still needs a tested pipeline to:

1. fetch and verify a base PBF and licence metadata;
2. apply diffs or periodically replace the extract;
3. rebuild/customise the routing graph as required by the engine;
4. stage and smoke-test it before an atomic deployment; and
5. expose graph timestamp and rollback state for route provenance.

OSM freshness does not solve temporary closures, construction, event controls
or incorrectly tagged bicycle access. Elevation is a separate dataset with its
own licence and refresh process. Those remain explicit quality gaps.

## Engine and provider comparison

Feature support below is established from first-party documentation. The
"London fit" is a hypothesis to test, not a claim of route quality.

| Candidate | Bicycle and multimodal capability | Control, licence and operation | London fit / principal gap | Disposition |
|---|---|---|---|---|
| **GraphHopper, self-hosted** | Built-in bike/racing-bike/MTB profiles; OSM surface, barrier and conditional-access handling; elevation, turn costs, alternatives, path details and custom models. The project also reads GTFS and supports time-dependent public transit. | [Apache-2.0 engine](https://github.com/graphhopper/graphhopper); Java library/server. Profiles and graph are prepared from a PBF; speed/hybrid modes trade flexibility for preprocessing and memory. [Profile documentation](https://github.com/graphhopper/graphhopper/blob/master/docs/core/profiles.md). OSM obligations remain. | Strong inspectability and a small London graph. Generic defaults may not reflect London traffic stress, protected junctions, towpaths or dismount expectations; custom weights need evidence. | **First self-hosted cycle-leg spike.** Do not use its transit feature until compared with Cutline's separate rule model. |
| **Valhalla, self-hosted** | Dynamic runtime bicycle costing, alternate routes, elevation; time-based and multimodal routes using OSM plus user-provided GTFS. Bicycle costing exposes preferences such as hills/roads. | [MIT engine](https://github.com/valhalla/valhalla); tiled C++ graph supports regional extracts and partial updates. [API overview](https://valhalla.github.io/valhalla/api/turn-by-turn/overview/) and [data sources](https://valhalla.github.io/valhalla/contributing/data/data-sources/). More components and operational tuning than the first GraphHopper test. | Excellent flexibility; generic costing still needs London validation. GTFS `bikes_allowed` is not enough for Cutline's time/direction rules. | **Second self-hosted candidate** if GraphHopper quality/control is insufficient or unified multimodal routing becomes desirable. |
| **OSRM, self-hosted** | Very fast route/table/match APIs. Supplied car, bicycle and foot Lua profiles can be changed, including fastest/safest-style variants. | [BSD-2-Clause engine and preprocessing pipeline](https://github.com/Project-OSRM/osrm-backend). Profile logic is applied at extraction, so profile changes require re-extract/contract or partition/customise/reload; see [profile docs](https://project-osrm.org/docs/v6.0.0/api/profiles.html). No native scheduled transit model and no first-class bicycle preference API comparable to the above. | Useful performance baseline, but more custom profile work and less native support for elevation/multimodal composition. The community demo is rate-limited and not a production SLA. | **Benchmark/control only**, unless its latency or matrix performance proves necessary. |
| **OpenTripPlanner 2, self-hosted** | Explicit `BICYCLE` mode means cycle throughout or take a bicycle onto transit and cycle after arrival. Uses OSM plus GTFS/NeTEx, real-time updates, elevation and configurable bicycle safety/flatness/time trade-offs. It exposes `ALLOWED`, `NOT_ALLOWED`, `NO_INFORMATION` for route/trip bike carriage. | [LGPL-3.0 project](https://github.com/opentripplanner/OpenTripPlanner); JVM graph build and service. [Routing modes](https://docs.opentripplanner.org/en/v2.1.0/RoutingModes/), [build/elevation controls](https://docs.opentripplanner.org/en/latest/BuildConfiguration/) and [BikesAllowed type](https://docs.opentripplanner.org/api/dev-2.x/graphql-gtfs/types/BikesAllowed). Operationally heavier than a cycle-leg microservice. | Closest conceptual prior art. Standard feed fields cannot express many London peak-direction, line-section, station and train-type restrictions; integration and extension work is the key unknown. | **Phase 3 whole-journey design candidate**, tested against the simpler station-pair composition approach. |
| **CycleStreets, hosted** | UK-focused REST routing with fastest, quietest and balanced plans; responses can include geometry, duration, quietness, elevation, provision, dismount and junction-delay detail. | API key required. CycleStreets says large/commercial use should use a paid SLA; current commercial price, redistribution, cache and attribution rights require a quote/contract. Sources: [services/API](https://www.cyclestreets.org/services/), [official API documentation](https://www.cyclestreets.net/api/) and [routing service specification](https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-14/documents/713464/586573606601729-service-definition-document-2024-05-05-2158.pdf). Proprietary hosted engine limits inspection. | Most credible UK-specialist route-quality comparator and may outperform generic defaults. Contract terms and update/SLA detail are unresolved. | **Hosted comparator and possible MVP provider**, conditional on written commercial/display/cache terms and benchmark results. |
| **GraphHopper Directions API** | Hosted GraphHopper routing, custom models and associated matrix/geocoding services. | Current [pricing](https://www.graphhopper.com/pricing/) lists €69/€199/€479 monthly for 5k/15k/50k daily credits; a standard 2–10-point route is [one credit](https://support.graphhopper.com/support/solutions/articles/44000718211-what-is-one-credit-). [Terms](https://www.graphhopper.com/terms/) allow use with or without a map but only temporary client caching and require a custom agreement to redistribute the API. The older terms' attribution text and newer [attribution page](https://www.graphhopper.com/attribution/) are not fully consistent, so confirm in contract. | Fastest route to a hosted GraphHopper trial, but less control and provenance than self-hosting. | **Useful spike fallback**, not a substitute for resolving retention and attribution in writing. |
| **Mapbox Directions API** | `mapbox/cycling` prefers shorter/safer routes, avoids highways and prefers bike lanes; supports up to 25 coordinates and up to two alternatives. No per-request quietness/stress/elevation preference comparable to CycleStreets/Valhalla. | [Directions docs](https://docs.mapbox.com/api/navigation/directions/) state 300 requests/minute and a 1,500 km cycling-request limit. Current [pricing](https://www.mapbox.com/pricing) gives 100k Directions requests/month free, then $2/$1.60/$1.20 per 1,000 by tier. [Attribution guidance](https://docs.mapbox.com/help/dive-deeper/attribution/) expressly covers Directions without a map and on a non-Mapbox map. Persistent retention and derivative-use rights should be confirmed under the current Product Terms before implementation. | Easy hosted test and clear scale pricing. Profile opacity and lack of cyclist controls limit explainability; not proved London-specific. | **Hosted benchmark or MVP fallback**, after terms review. |
| **HERE Routing v8** | `transportMode=bicycle`, elevation-aware ETA and dismount/walk sections. HERE states that bicycle routing uses the pedestrian network where roads are considered cycle-open. | Current [bicycle documentation](https://docs.here.com/routing/docs/routing-v8-bicycle-routing) labels the feature **beta**. The no-payment Limited plan has 1,000 requests/day and [10 bicycle-routing requests/second](https://www.here.com/get-started/pricing/rps-limits-excluded-use-cases); higher/commercial terms vary by plan. Route handles are not persistent storage. | Beta status and pedestrian-network basis are significant risks for nuanced London cycling. | **Deprioritise** unless an empirical test shows a material quality advantage. |
| **Google Routes API** | Opaque hosted bicycle route and separate transit mode; no Cutline rule hooks. | Restricted caching and Google-map display; multi-source derivation/composition needs clarification as above. | Potentially good consumer-quality comparator, but poor control and reproducibility. | **Comparator only; not the base architecture.** |

Software licence shorthand is not a full dependency audit. Each engine image,
elevation dataset, basemap, geocoder and hosted service brings separate notices
and terms.

## Quality, freshness and cost test required before selection

The Phase 4 spike should freeze a timestamped set of roughly 25 London cycle
legs, then run exactly the same coordinates and rider assumptions through
GraphHopper, CycleStreets and one of Valhalla or Mapbox. Include:

- protected Cycleways and recently changed junctions;
- contraflow cycle streets, modal filters and conditional access;
- parks/towpaths, poor surfaces, stairs, barriers and dismount sections;
- Thames crossings and station entrances on opposite sides of large stations;
- steep segments, fast hostile arterials and routes where a quiet detour is
  rational; and
- a recently closed or edited segment to measure update lag.

Record route and graph timestamp, snapped endpoints, geometry, ETA, elevation,
walking/dismount sections, illegal manoeuvres, protected-infrastructure share,
high-stress-road exposure, turn burden and reviewer preference. Publish enough
method detail to reproduce any Google comparison. A route is disqualified for a
known illegal movement even if it has the best ETA.

For workload/cost, measure the actual station-pair algorithm: one direct route,
origin-to-candidate routes, candidate-to-destination routes, retries and map/
geocoder calls. Use straight-line or cheap graph bounds before paid routes,
batch/matrix endpoints where their bicycle semantics match, request quotas,
timeouts and a circuit breaker. Do not design around a vendor free tier.

## Gaps and risks

| Risk / gap | Consequence | Mitigation or gate |
|---|---|---|
| OSM tagging completeness and inconsistent cycle detail | Legal but unpleasant or impossible routes | Corpus-based inspection; expose feedback/provenance; maintain corrections upstream where licensable. |
| Temporary closures, construction and events | Stale route can be unsafe or unusable | Record graph age; investigate authoritative closure feeds; warn rather than imply real-time knowledge. |
| Opaque hosted weighting | Cannot explain why a route is quiet/safe | Prefer inspectable engine for baseline; describe provider result as an estimate, not a safety guarantee. |
| ODbL boundary misunderstood | Source/distribution non-compliance | Keep OSM, transit and rules as separate databases; retain build recipes and notices; legal review before public launch. |
| Public OSMF services used as infrastructure | Blocking, no SLA, poor autocomplete | Contract or self-host tiles/geocoder; switchable endpoints from day one. |
| Hosted retention/display terms conflict with hybrid composition | Cannot persist, rank or render the intended product | Obtain written CycleStreets/Mapbox/Google terms for exact data flow before committing. |
| Station geocoder identity differs from timetable identity | Route snaps to wrong entrance/station | Geocode to coordinates, then resolve to authoritative transit stop IDs; retain both and show entrance assumptions. |
| Routing graph update interrupts service | Stale data or downtime | Staged immutable builds, smoke corpus, atomic swap, timestamp and rollback. |
| Per-leg calls multiply with candidate stations | Cost/latency grows quadratically | Candidate bounds, matrices/isochrones where valid, concurrency caps, cache only where licence permits. |
| Provider claims are not London evidence | Premature architecture choice | Complete the fixed benchmark before ADR/provider selection. |

## Phase 2 gate implications

The map/cycle-routing portion of the gate is **conditionally passed**:

- **Plausible cycle-routing path:** yes — self-hosted GraphHopper on OSM, with
  Valhalla and hosted CycleStreets as credible alternatives.
- **Legally credible map-data path:** yes — OSM under ODbL, MapLibre rendering,
  and contracted or self-hosted tiles/geocoding, with visible attribution and a
  documented derivative-database boundary.
- **Machine-operational path:** yes — regional extract plus replication/rebuild,
  staged graph deployment and recorded provenance.
- **Not yet demonstrated:** London route quality, temporary-closure coverage,
  the exact cost envelope, and commercial cache/display rights for any hosted
  provider.

Phase 3 should therefore design around a provider interface rather than a
vendor response schema, preserve separate cycle/transit/rule provenance, and
select the Phase 4 engine only after the corpus benchmark and applicable terms
review. Google-specific content must not enter the OSM benchmark/training data
or appear on a non-Google map.
