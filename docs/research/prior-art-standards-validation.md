# Prior art, standards, and validation journeys

**Research status:** Phase 2 workstream, checked 2026-08-09  
**Scope:** carrying a private, conventional, full-size bicycle on public
transport; not bike share or park-and-ride  
**Method:** current primary specifications, project documentation, and official
operator/Rail Delivery Group pages were preferred. A negative finding below
means that no suitable field or published feed was found in the cited material;
it is not proof that no private or undocumented system exists.

## Decision summary

There is strong open-source prior art for calculating
`bike -> transit -> bike` itineraries. OpenTripPlanner (OTP) is the clearest
reference implementation: its `BIKE` mode explicitly means either cycling all
the way or taking the bicycle on public transport and cycling after alighting.
It only does the latter when the source data supplies bicycle permission.

The data model, rather than the path-search algorithm, is the hard part for
Cutline:

- GTFS Schedule has a useful trip-level `bikes_allowed` tri-state, but it cannot
  directly express London's line-section, board/alight-station, direction,
  time-window, bike-type, reservation, capacity, or staff-discretion rules.
- GTFS-Realtime has no bicycle-permission update. An alert can target an
  agency, route, trip, stop, and time range, but a bike-specific change would be
  unstructured text or a producer-specific convention.
- NeTEx/Transmodel is materially richer. Its service-facility vocabulary
  distinguishes cycles allowed, cycles in a van or carriage, cycles with a
  reservation, and no cycles; service facilities can apply to a vehicle
  journey or a journey part, and the wider model has validity conditions and
  equipment. That is promising as a design reference, not evidence that a UK
  feed populates those concepts or that an engine preserves them.
- The current UK rail timetable interface has one machine-readable bicycle
  signal: CIF's schedule-level reservation code `E` means bicycle reservations
  are essential. It is not a general allow/deny or restriction model. The
  operating rules remain distributed across operator pages and TfL prose/PDFs.

**Recommendation:** start Phase 3 with a deliberately bounded station-pair
orchestrator and a first-class Cutline eligibility overlay. Do not yet make OTP
the product's source of truth for bicycle eligibility. Preserve an engine
adapter boundary and run an OTP spike after the same normalized rules and
timetable identities pass the validation fixtures below. This makes the naive
implementation an executable oracle for an engine comparison rather than
throwaway work.

This workstream supports a **conditional go** toward routing design: a plausible
representation and an open-source engine path exist. It does **not** by itself
satisfy the Phase 2 data-source gate, because an authoritative machine-readable
London bicycle-rule feed has not been demonstrated.

## The permission predicate Cutline actually needs

A recommendation should only be valid when all relevant dimensions agree:

```text
eligible(
  bicycle class,
  operator and service brand,
  line / route and physical section,
  concrete trip and train type,
  boarding and alighting stations,
  travel direction,
  local date and time at the rule's reference point,
  reservation state,
  station traversal,
  current operational state
)
```

The result is not simply boolean. At minimum it needs `allowed`, `forbidden`,
`unknown`, and `allowed-but-not-guaranteed`, plus the matched source, source
version/check date, explanation, and any reservation or capacity condition.
Treating absent data as allowed would violate the product brief's safety goal.

## Standards comparison

| Source/model | What it can represent | Granularity useful to Cutline | Important gap |
| --- | --- | --- | --- |
| GTFS Schedule | `trips.txt.bikes_allowed`: `0`/blank unknown, `1` at least one bicycle can be accommodated, `2` no bicycles; trip calendar, stop sequence, direction; station pathways and generic transfer times | A particular scheduled trip, provided the producer sets the field. Time and direction can be represented indirectly by distinct trips. | No rule validity window independent of a trip; no partial-trip permission; no reservation state, exact capacity, bicycle class, crowding guarantee, or bike-specific station-path permission. Pathways describe station movement but do not say a full-size bicycle may use an edge. |
| GTFS-Realtime | Delays, cancellations, added/replacement trips, alerts, vehicle positions; alerts can be scoped to agency/route/trip/stop and active periods | Can invalidate or retime the underlying service and can carry a textual warning. | No bike permission/capacity field and no standard bicycle alert effect. A new/replacement trip also has no realtime override for static `bikes_allowed`. |
| NeTEx / Transmodel | Rich timetable and validity model; service facility values include `cyclesAllowed`, `cyclesAllowedInVan`, `cyclesAllowedInCarriage`, `cyclesAllowedWithReservation`, and `noCycles`; monitored journey-part facilities and equipment concepts exist | Potentially service, journey, part of journey, facility/equipment, reservation, and validity-condition level. Better semantic fit for partial-route and rolling-stock distinctions. | Capability is not availability. National profiles select subsets; producers may omit fields; consuming engines may flatten them. OTP says its supported Nordic NeTEx profile lacks a place for bicycle conveyance and provides a ferry-specific override, direct evidence of profile/import loss. |
| UK RDG timetable (CIF / RSPS5046) | Scheduled train identity, operating dates/days, locations/times, operator-related fields, plus reservation code `E` for “reservations for bicycles essential” | A schedule can be flagged reservation-essential. | No general bicycle allowed/forbidden value, capacity, bike class, section, station access, or crowding state. A blank reservation field does not prove that a bicycle is allowed. |
| TfL/operator publications | The actual user-facing rules: line sections, directions, time bands, station exceptions, bike classes, reservation and discretion | Sufficiently detailed to author a conservative rule overlay with provenance. | Mostly prose/PDF and separately maintained by each authority/operator. No open normalized rules feed was identified in this workstream. |

### GTFS details

The [GTFS Schedule reference](https://gtfs.org/documentation/schedule/reference/)
(revised 2026-04-27; checked 2026-08-09) defines `bikes_allowed` on a trip. Value
`1` only claims capacity for **at least one** bicycle, not that space is
available to this rider. Value `0` is explicitly “no information”, so it must
map to `unknown`, not `allowed`.

The same specification provides stop hierarchies, `pathways.txt`, levels,
stairs, traversal times, widths, and `transfers.txt.min_transfer_time`. Those
are useful inputs to a bike-handling cost, but the documented transfer time is
for a typical rider and no pathway field grants bicycle access. A Cutline rule
or station override is still needed for prohibitions such as a non-folded bike
at DLR Bank or a forbidden Elizabeth-line-to-Tube interchange.

The [GTFS-Realtime reference](https://gtfs.org/documentation/realtime/reference/)
and [service-alert documentation](https://gtfs.org/documentation/realtime/feed-entities/service-alerts/)
(checked 2026-08-09) enumerate their messages and alert effects. They can
identify affected trips and stations, cancel services, and communicate an
“other effect” in text, but they define no equivalent of `bikes_allowed`.
Consequently, a rail-replacement bus or temporary no-bikes instruction cannot
be made safely machine-actionable without producer convention or Cutline-side
interpretation.

### NeTEx and Transmodel details

The CEN project's [NeTEx overview](https://transmodel-cen.eu/index.php/netex/)
and [current schema repository](https://github.com/TransmodelEcosystem/NeTEx)
(checked 2026-08-09) describe NeTEx as the scheduled-data implementation of
Transmodel. The repository identifies v2.0 as the current stable branch and
v2.0.0 (February 2026) as the production release matching the revised CEN
documents.

The UK Department for Transport's
[TransXChange schema guide](https://www.transxchange.org.uk/schema/2.5/doc/TransXChangeSchemaGuide-2.5-v-59.pdf)
documents the reused NeTEx service-facility enumeration with the cycle values
listed in the table above. The Transmodel
[facility-monitoring model](https://transmodel-cen.eu/index.php/oper/)
also distinguishes facilities applying to a whole vehicle journey from those
available only on a journey part. This is substantially closer to Cutline's
domain than GTFS's one trip flag.

There are two cautions. First, the values still do not themselves encode TfL's
arbitrary peak-direction logic; they must be attached to the correct journey,
journey part, and availability condition. Second, schema capability is often
lost at a profile or importer boundary. OTP's
[build configuration](https://docs.opentripplanner.org/en/latest/BuildConfiguration/)
states that its Nordic profile has no bicycle-conveyance location and therefore
assumes most ferries carry bicycles unless configured otherwise. Cutline should
test the exact profile and importer, not award “NeTEx support” as a checkbox.

### UK rail and TfL reality

The official [RSPS5046 timetable interface specification](https://www.rspaccreditation.org/downloadPublic.php?did=c5VkXAQOgMj8q024cALYymTpxTFaroiwLL7mvDA0A3UB5FJKuO)
(version 04-02, issued 2025-06-03; checked 2026-08-09) defines the CIF Basic
Schedule reservation character `E` as bicycle reservations essential. The
[ASSIST document index](https://www.rspaccreditation.org/publicDocumentation.php)
is the version source. This is useful but asymmetric: it can prove a
reservation requirement when present, but cannot establish general permission
when absent.

The [National Rail bicycle page](https://www.nationalrail.co.uk/on-the-train/train-travel-with-bicycles/)
and [operator policy index](https://www.nationalrail.co.uk/on-the-train/train-travel-with-bicycles/cycle-policies/)
(checked 2026-08-09) explicitly direct riders to each train company's policy
and warn that space may require a reservation. The differences are structural,
not cosmetic:

- [Thameslink](https://www.thameslinkrailway.com/travel-information/on-board/bringing-a-bike)
  forbids regular bikes on trains travelling toward London if timed to arrive
  at or pass a central London station 07:00-10:00, and away from London if
  timed to depart/pass centrally 16:00-19:00. Bedford-Luton Airport Parkway is
  an exception. No booking is required, but staff can refuse/remove a bike for
  lack of space.
- [GWR](https://www.gwr.com/travelling-with-us/on-our-trains/bringing-your-bike)
  recommends reservations and says unreserved bikes cannot travel on trains
  arriving Paddington 07:30-09:30 or departing it 16:00-19:00. Its Night
  Riviera requires a reservation. That cannot be reduced to one
  operator-level allow/deny value.
- [Southeastern](https://www.southeasternrailway.co.uk/travel-information/on-board-the-train/cycles)
  forbids regular bikes on specified London corridors during defined peak
  arrivals/departures, needs no booking, has train-dependent capacity, and can
  still refuse boarding when busy.

TfL's [cycles on public transport page](https://tfl.gov.uk/modes/cycling/cycles-on-public-transport)
and [current map](https://content.tfl.gov.uk/cycles-on-public-transport-map.pdf)
(checked 2026-08-09) demonstrate still finer granularity: Underground line
sections; DLR Bank exclusion; weekday windows; public-holiday exceptions;
counter-peak exceptions at Liverpool Street and Paddington; and named
Elizabeth-line interchanges where a non-folded bicycle cannot transfer to the
Tube. The same page now distinguishes non-folding e-bikes, which have been
banned on most TfL rail modes since 2025-03-31. This validates the product
brief's choice not to let other bicycle classes silently inherit a conventional
full-size-bike rule.

## Open-source and product prior art

| Project/product | Demonstrated capability | Cutline assessment |
| --- | --- | --- |
| OpenTripPlanner 2 | Open-source multimodal routing over OSM plus GTFS/NeTEx and realtime inputs. `BIKE` explicitly covers carrying the bicycle on transit, conditional on permission data. Bike boarding cost, board slack, bike/walk reluctance, and bike-specific transfer generation are configurable. | Strongest engine candidate and comparison baseline. Native GTFS permission is too coarse; source `unknown` and London exceptions need a pre-search overlay, transformed feed, or engine extension. Verify that explanations preserve the matched Cutline rule. |
| MOTIS | Active MIT-licensed engine supporting OSM, GTFS, NeTEx, GTFS-RT/SIRI, bicycle routing, and combined modes. | Worth a later benchmark for performance and NeTEx ingestion. Its public feature description does not establish private-bike-on-board eligibility enforcement, so do not assume combined bicycle/transit means the bike stays with the rider. |
| Valhalla | Open-source OSM bicycle routing and GTFS “multimodal” routing. Its own API overview describes multimodal as **walking** plus public transit. | Viable cycle-leg candidate, not demonstrated prior art for bike carriage. Composition and all eligibility remain Cutline's responsibility. |
| National Rail journey planner / PlusBike | National Rail tells users to open PlusBike information on journey results and consult operator policies. | Useful presentation precedent for attaching policy to a concrete result, but not evidence of a public rules API or bike-first optimization. |
| TfL cycle map/page | Authoritative visual/prose explanation of permitted line sections, windows, and exceptions. | Strong provenance and validation oracle; not a routing engine or normalized feed. The map's separate licensing notice also means it should not be copied into a product without the separate map/licensing workstream's approval. |

Primary project sources checked 2026-08-09:

- [OTP current routing modes](https://docs.opentripplanner.org/en/latest/RoutingModes/)
- [OTP product overview](https://docs.opentripplanner.org/en/dev-2.x/Product-Overview/)
- [OTP data sources](https://docs.opentripplanner.org/en/latest/Data-Sources/)
- [OTP route-request configuration](https://docs.opentripplanner.org/en/dev-2.x/RouteRequest/)
- [MOTIS repository and feature list](https://github.com/motis-project/motis)
- [Valhalla API overview](https://valhalla.github.io/valhalla/api/)

No examined engine eliminates the need for Cutline's rule source, identifier
mapping, provenance, and conservative unknown handling. Engine selection can
improve candidate search and ranking; it cannot manufacture missing permission
facts.

## Naive search versus an engine

### Recommended Phase 3 starting point

Build a bounded, rule-first station-pair search with replaceable interfaces:

1. A cycle router supplies origin-to-station, station-to-destination, and
   cycle-only costs.
2. A timetable adapter enumerates concrete transit legs and preserves trip,
   operator, service brand, board/alight stop, direction, and local times.
3. An eligibility service evaluates every transit leg and station traversal
   against versioned rules. `unknown` is rejected or visibly withheld, never
   silently promoted to allowed.
4. A ranker adds waiting, board/alight slack, bike-carry and transfer penalties,
   reservation burden, fragility, and uncertainty.
5. The result retains a machine-readable decision trace and a user-facing
   explanation.

This is preferable as the first spike because it isolates the unresolved
question—can official rules be joined reliably to concrete services?—without
also debugging a large engine and feed conversion. It also makes it easy to
limit initial candidates to one transit leg and nearby stations, which matches
the product hypothesis.

It should not become a home-grown general journey planner. Move the transit
candidate search behind the engine adapter once the following are true:

- transfers or candidate volume make bounded enumeration miss useful results or
  exceed the agreed latency;
- London timetable data can be loaded with stable trip/operator identifiers;
- the engine can be given only eligible boarding/alighting combinations, or its
  output can be exhaustively revalidated without losing viable alternatives;
- the same fixture set produces equivalent eligibility decisions and
  explanations.

OTP is the first engine to spike because it actually documents bicycle-on-
transit semantics and already separates street access/egress from a
multi-criteria transit search. MOTIS should only displace it after a small
proof that bike carriage and rule provenance survive its data path. Valhalla is
better evaluated as a cycle-leg provider.

## Representative London validation suite

Use a conventional, non-electric, non-folding bicycle unless the case says
otherwise. Run weekday cases on an ordinary Monday-Friday that is not a public
holiday. Times below are rule-boundary targets; select and freeze a real service
whose published timing satisfies the stated condition, recording timetable
version and trip identity. Each case should test both the candidate result and
the explanation/provenance.

| ID | Journey and time fixture | Required result | Edge exposed |
| --- | --- | --- | --- |
| LO-AM-IN | Walthamstow Central -> Liverpool Street, service in 07:30-09:30 | Reject carriage. | London Overground normal morning peak, inbound. |
| LO-AM-OUT | Liverpool Street -> Walthamstow Central, same weekday band | Allow subject to space; cite the Liverpool Street counter-peak exception. | Same line and time, opposite direction flips result. |
| LO-PM-PAIR | Repeat the pair in 16:00-19:00 | Walthamstow -> Liverpool Street may use the arriving-at-Liverpool-Street exception; reverse direction is rejected. | Evening exception reverses the morning result. |
| EL-PAD-PAIR | Ealing Broadway -> Paddington and Paddington -> Ealing Broadway, 08:00-09:00 | Inbound arrival is rejected; westbound departure is permitted subject to space. | Elizabeth line terminal, direction, and whether the rule references arrival or departure. |
| BOUNDARY | Run one Overground or DLR non-Bank candidate at 09:29:59 and 09:30:00; repeat at 15:59:59/16:00:00 and 18:59:59/19:00:00 | Flip exactly at the published boundary, using Europe/London local time. | Inclusive/exclusive bounds, timezone, and explanation wording. |
| HOLIDAY | Repeat a normally prohibited 08:30 TfL case on a public holiday | Permit where TfL's weekend/public-holiday rule applies. | Calendar exception rather than merely day of week. |
| DLR-BANK | Greenwich -> Bank at 11:00; compare Greenwich -> Tower Gateway at 11:00 | Reject the Bank candidate even off-peak; permit a valid non-Bank DLR candidate. | Station-specific absolute ban. |
| JUBILEE-SECTION | Stratford -> Canning Town at 11:00; compare Canning Town -> Westminster | Permit only the outer Stratford-Canning Town section. | Same line and off-peak time, but board/alight section changes eligibility. |
| EL-TUBE-XFER | West London -> central London at 11:00 with a candidate changing from Elizabeth line to Bakerloo at Paddington | Reject that interchange for the non-folded bike; offer cycling from Paddington or a different eligible station. | A permitted train leg does not imply a permitted station/mode transfer. |
| TL-AM | St Albans City -> Farringdon, timed to arrive/pass centrally at 08:30; reverse-direction comparison | Reject the inbound train; permit the reverse subject to space. | Thameslink's 07:00-10:00 central-London timing and direction. |
| TL-EXCEPTION | Bedford -> Luton Airport Parkway in the morning peak | Permit subject to space despite the general Thameslink peak rule. | Named subnetwork exception must outrank a broad operator rule. |
| GWR-RES | Reading -> Paddington, timed to arrive 08:00-09:00, run with and without a confirmed cycle reservation | Reject/withhold the unreserved candidate; allow the reserved candidate subject to the exact service policy. | Reservation state and CIF `E` are not the same as generic permission. |
| CROSS-OP | Blackheath -> St Albans City via Southeastern and Thameslink, once off-peak and once in morning peak | Evaluate every leg independently; off-peak may pass, while any forbidden leg invalidates the whole candidate. Show both operator sources. | Cross-operator identity and conjunctive eligibility. The concrete interchange should be frozen after timetable selection. |
| REPLACEMENT | Any otherwise-valid National Rail journey replaced wholly or partly by a bus during engineering work | Reject the non-folding-bike bus leg and do not treat ticket acceptance as bike acceptance. | Realtime disruption can change transport mode and eligibility. |
| LAST-SERVICE | A long outer-London journey departing just after the last eligible rail service | Return cycle-only or no hybrid result, not a fabricated frequency-based leg. | No-service edge and day boundary. |
| CROWDING | Any off-peak Thameslink/Southeastern case whose rule permits bikes but whose policy makes space discretionary | Mark `allowed-but-not-guaranteed`; never promise boarding. | Permission versus capacity and staff discretion. |
| BIKE-CLASS | Repeat one valid TfL rail case with a non-folding e-bike | Reject under TfL's current e-bike policy while leaving the conventional-bike result unchanged. | Bike-class separation and rule precedence. |

For every fixture, capture:

- input coordinates, requested depart/arrive-by semantics, timezone, and bicycle
  class;
- timetable/feed version, trip/service/operator IDs, board and alight stops, and
  the rule's evaluated local times;
- each matched rule, precedence, source URL, source checked/effective dates, and
  final decision;
- cycle-only and hybrid durations split into riding, waiting, in-vehicle,
  interchange, and explicit slack;
- whether the engine/search generated the candidate, whether the eligibility
  overlay rejected it, and the explanation shown to the rider.

## Risks and controls

| Risk | Severity | Control / Phase 3 implication |
| --- | --- | --- |
| Missing data is interpreted as permission | Critical | Closed-world eligibility for the initial scope: unknown is not recommended; report coverage separately. |
| A timetable trip cannot be joined to the correct operator/service rule | Critical | Preserve native IDs and add an auditable identity crosswalk. Block recommendation when the join is ambiguous. |
| Broad rules override a more specific section, station, exception, or reservation rule | Critical | Define deterministic precedence: bicycle class and explicit prohibition; temporary rule; trip/train; section/station; direction/time; broad operator default. Record all matches. |
| Human-readable sources change silently | High | Store source URL, checked/effective date, normalized diff, reviewer, and expiry/recheck schedule. Run boundary fixtures after every rule update. |
| NeTEx schema capability is mistaken for populated feed coverage | High | Inspect actual UK profile/feed instances and field population before choosing it as a source. |
| Engine importer flattens journey-part or reservation semantics | High | Round-trip golden fixtures through the importer/API and compare with the rule-first oracle. |
| Realtime cancellations or replacement buses leave a formerly valid bike leg visible | High | Revalidate mode and every leg after realtime updates; treat unstructured alerts conservatively and show freshness. |
| Station traversal is technically connected but impractical or forbidden with a bike | High | Separate station eligibility from generic pathways; maintain explicit overrides and handling time. |
| Capacity and staff discretion are shown as a guarantee | High | Distinguish legal/published permission from predicted or unknown capacity; use `allowed-but-not-guaranteed`. |
| Validation fixtures rot with timetable changes | Medium | Pin source snapshots and express the rule condition as well as the example trip; refresh concrete trip IDs on a controlled cadence. |

## Gate implications and falsification tests

This workstream demonstrates:

- a viable open-source engine path (OTP);
- a minimal interoperable field for simple cases (GTFS `bikes_allowed`);
- a richer reference vocabulary for Cutline's internal model (NeTEx/
  Transmodel); and
- a practical fallback: normalized, provenance-bearing rules over concrete
  timetable legs.

It also leaves these required Phase 2 questions open for the other workstreams:

1. Which TfL/National Rail source supplies the necessary London timetable and
   service identities under usable terms?
2. Can those identities be mapped consistently to rule owner, operator/service
   brand, direction, and train type?
3. Is any authoritative structured carriage-policy or PlusBike feed available,
   or must initial rules be manually normalized from prose?
4. What update cadence and operational ownership make that manual layer
   credible?

Before the Phase 4 technical spike, use the validation suite as a gate. A
reasonable proposed threshold is:

- 100% of fixtures with a published prohibition are rejected;
- 100% of recommended transit legs have a non-unknown decision and direct
  provenance;
- all direction/time boundary and exception pairs flip as specified;
- every timetable leg resolves unambiguously to its governing rule, or is
  withheld; and
- replacing the naive candidate search with OTP does not change eligibility or
  explanation, only the candidate set/ranking.

The core hypotheses should be revised or stopped if a representative sample of
London services cannot be mapped deterministically to governing rules, if rule
changes cannot be detected and reviewed operationally, or if avoiding unknown
eligibility suppresses most otherwise useful journeys. Those outcomes would
show that better routing search cannot fix the actual feasibility constraint.
