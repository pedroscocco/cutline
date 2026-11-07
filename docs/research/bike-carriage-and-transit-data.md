# Bicycle carriage rules and transit data for London routing

**Status:** Phase 2 research note

**Checked:** 2026-08-09 (Europe/London)

**Scope:** Full-size conventional bicycles on TfL rail modes and the London-facing National Rail operators most relevant to a first Cutline release; the timetable, topology, service and disruption data needed to evaluate an itinerary against those rules.

## Executive finding

A defensible implementation path exists, but bicycle carriage is not a single `peak_allowed` attribute and there is no one demonstrably complete, open rule feed.

- TfL publishes authoritative, detailed human-readable rules. They depend on mode, line section, direction, event time, weekday/public-holiday status, station and bicycle type. TfL's public API exposes journey, timetable, stop, accessibility and live-service data, but its documented stop metadata does not expose a bicycle-carriage rule field.
- National Rail's public guidance delegates to each train operator. The rules additionally depend on the train's arrival/departure time at an anchor station, entire-train journey, route zone, service product, reservation status and staff/capacity discretion.
- National Rail's licensed Real Time Journey Planning (RTJP) interface documents structured cycle-policy fields, including `cycleAllowed`, `typesOfCycle`, `reservationRequired` and `numberOfCycleSpaces`, plus a prose policy description. This is the best machine-readable rule lead found, but access is formal/licensed and cost-recovery, examples do not prove current coverage, and the prose field may still carry important nuance.
- Planned services can be built from TfL's timetable/Journey Planner data and Network Rail schedule data. Darwin adds real-time predictions, platform changes, cancellations and short-notice schedule changes. Stop topology and accessibility remain separate concerns.
- The safe product approach is therefore a **versioned, provenance-rich manual rule layer**, checked against RTJP where available, joined to a normalized planned-service graph, with live disruption/capacity treated as warnings or overrides. “Unknown” must remain a first-class result.

**Phase 2 gate implication:** this workstream supports a **conditional pass, not a production-readiness pass**. Before the Phase 4 spike, Cutline should prove credentialed access and licensing for its chosen rail feeds, replay representative itineraries through the proposed rule model, and show identifier joins across the data sources. The evidence and acceptance tests are specified below.

## Evidence method and confidence

The research used operator or infrastructure-owner pages, published conditions of carriage, official developer documentation and official data licences. Pages were opened and checked on the date above; a checked date is not an assurance that the publisher updated the page that day. Search snippets, third-party summaries and journey-planning apps were not treated as authority.

Confidence labels used below:

- **High:** explicit current rule on the responsible operator's site or in its conditions of carriage.
- **Medium:** official developer documentation or data inventory, but behavior/access still needs an authenticated integration test.
- **Unknown:** the source does not state the point, sources appear inconsistent, or staff/capacity determines the outcome.

## TfL: authoritative full-size bicycle rules

TfL distinguishes a conventional non-folding bicycle from both a folded bicycle and a non-folding e-bike. Cutline cannot safely infer one from another.

The primary customer guidance is [TfL: Cycles on public transport](https://tfl.gov.uk/modes/cycling/cycles-on-public-transport). The April 2026 [cycles-on-public-transport map (PDF)](https://content.tfl.gov.uk/cycles-on-public-transport-map.pdf) is a useful visual cross-check. The contractual source is the current [TfL Conditions of Carriage (PDF)](https://content.tfl.gov.uk/tfl-conditions-of-carriage.pdf), especially sections 9.8–9.12.

### Base rules by mode

Unless stated otherwise, weekday means Monday to Friday excluding public holidays. “Peak” below is 07:30–09:30 and 16:00–19:00; the direction-specific exceptions matter.

| Mode | Full-size conventional bicycle | Material exceptions and implementation notes | Confidence |
|---|---|---|---|
| London Underground | Only on the listed surface sections; generally before 07:30, 09:30–16:00 and after 19:00 on weekdays, and all day weekends/public holidays | The detailed permitted sections are below. Non-folding bicycles must not be taken on moving escalators. | High |
| London Overground | Generally the same off-peak windows, all day weekends/public holidays | On the Liverpool Street–Chingford/Enfield Town/Cheshunt branches, the counter-peak direction is allowed: depart Liverpool Street 07:30–09:30; arrive Liverpool Street 16:00–19:00. | High |
| Elizabeth line | Direction- and section-specific | From Shenfield/western branches into central London, morning restrictions are anchored to arrival at Liverpool Street/Paddington. In the reverse direction, evening restrictions are anchored to departure. Paddington–Abbey Wood uses both peak windows in both directions. Interchange restrictions below matter. | High |
| DLR | Before 07:30, 09:30–16:00 and after 19:00 weekdays; all day weekends/public holidays | Only folded bicycles may travel to or from Bank at any time. The customer page states this Bank exception; section 9.12 of the Conditions of Carriage does not spell it out, so retain source/version provenance. | High, with source tension |
| Bus | Not permitted | A folded bicycle may be accepted at the driver's discretion, but that is not permission for a full-size bicycle. | High |
| Tram | Not permitted | Folded bicycles are permitted. | High |
| London Cable Car | Conventional bicycles permitted at any time | E-bikes are not permitted, folded or unfolded. | High |
| River | Operator-specific | TfL says to check with the individual river operator; this is an explicit unknown until operator coverage is researched. | High for the delegation; unknown per operator |
| Woolwich Ferry | Permitted | TfL's e-bike exception also permits e-bikes here. Operational disruption still applies. | High |
| Silvertown Tunnel cycle shuttle | Permitted subject to shuttle terms | TfL lists the shuttle among the places where an e-bike can travel. This is a shuttle, not ordinary bus carriage. | High |

### Underground sections on which a full-size bicycle may travel

The time rules above still apply unless the TfL source explicitly provides a direction-specific exception.

| Line | Permitted section(s) |
|---|---|
| Bakerloo | Queen's Park–Harrow & Wealdstone |
| Central | Leyton–Epping; Newbury Park–Hainault; White City–Ealing Broadway; White City–West Ruislip |
| Circle | Entire line |
| District | Entire line |
| Hammersmith & City | Entire line |
| Jubilee | Stratford–Canning Town; Finchley Road–Stanmore |
| Metropolitan | Entire line |
| Northern | Golders Green–Hendon Central; Colindale–Edgware; East Finchley–Mill Hill East; East Finchley–High Barnet |
| Piccadilly | Oakwood–Cockfosters; Barons Court–Hounslow West; Barons Court–Uxbridge |

There is an apparent precision mismatch worth resolving with TfL: the general customer page applies the standard peak windows to Underground sections, while section 9.9 of the Conditions of Carriage expresses the Bakerloo restriction directionally around Queen's Park. Until TfL confirms the intended interpretation, the conservative rule is the general peak restriction and the discrepancy should remain a tracked source conflict rather than be silently normalized away.

### Elizabeth line detail

| Section/direction | Weekday permission for a full-size conventional bicycle |
|---|---|
| Shenfield → Liverpool Street | Train may arrive Liverpool Street before 07:30, 09:30–16:00 or after 19:00; not 07:30–09:30 |
| Liverpool Street → Shenfield | Train may depart Liverpool Street before 16:00 or after 19:00; the published restriction is the evening peak direction |
| Western branches → Paddington | Train may arrive Paddington before 07:30, 09:30–16:00 or after 19:00; not 07:30–09:30 |
| Paddington → western branches | Train may depart Paddington before 16:00 or after 19:00; the published restriction is the evening peak direction |
| Paddington ↔ Abbey Wood | Before 07:30, 09:30–16:00 or after 19:00 |
| All Elizabeth line sections | All day weekends/public holidays |

TfL also says a passenger with a full-size bicycle cannot change from the Elizabeth line to the Underground at Tottenham Court Road (Central/Northern), Bond Street (Jubilee), Paddington (Bakerloo), Liverpool Street (Central/Northern) or Stratford (Central). This must be modeled as an interchange constraint, not a train-leg constraint.

### Bicycle type and physical-access rules

- TfL permits folded bicycles, including folded e-bikes, almost everywhere at any time, subject to busy-vehicle discretion on buses. It bans e-bikes on the cable car.
- TfL bans non-folding e-bikes on the Underground, London Overground, Elizabeth line and DLR. It says this includes ordinary bicycles converted to e-bikes. A “full-size bike” option therefore needs at least `conventional` versus `electric`; fold state is separate.
- A legal rail leg may still be unusable because of stairs, a lift outage or a platform gap. TfL says all Elizabeth line and DLR stations and many Overground/Underground stations are step-free, but [step-free does not necessarily mean level boarding](https://tfl.gov.uk/transport-accessibility/wheelchair-access-and-avoiding-stairs). [TfL's step-free programme](https://tfl.gov.uk/travel-information/improvements-and-projects/step-free-access) and staff-help guidance are inputs, not proof that a bicycle can traverse a station.
- The [official UK bank-holiday JSON](https://www.gov.uk/bank-holidays.json) can supply the calendar needed by rules that exclude public holidays. The engine must apply the England and Wales calendar in Europe/London local time.

## National Rail: operator rules relevant to London

[National Rail's bicycle guidance](https://www.nationalrail.co.uk/on-the-train/train-travel-with-bicycles/) explicitly says to check the relevant operator; its [cycle-policy directory](https://www.nationalrail.co.uk/on-the-train/train-travel-with-bicycles/cycle-policies/) links those policies. Condition 22 of the [National Rail Conditions of Travel (PDF)](https://assets.nationalrail.co.uk/e8xgegruud3g/77fuBWp62YPSrGwBP1mNQX/5f912e6484a2dc7efbad3b4ed0c9b383/National_Rail_Conditions_of_Travel_2024.pdf) permits operators to impose time/day restrictions, charges and reservations and requires them to publish their policy. It also records remedies when a reservation is not honored.

The following is decision-useful coverage of London terminals and commuter corridors, not a claim of exhaustive UK coverage. Every row was checked against the linked operator source on 2026-08-09.

| Operator | Full-size bicycle rule that affects London routing | Reservation/capacity | Source; confidence |
|---|---|---|---|
| Thameslink | Weekdays excluding public holidays: no bicycle on a train timed to arrive at or pass through central London 07:00–10:00, or timed to depart/pass through central London 16:00–19:00. Bedford–Luton Airport Parkway is unrestricted. | No booking. Staff may refuse a busy train; no full-size bicycle on rail-replacement buses. | [Thameslink](https://www.thameslinkrailway.com/travel-information/onboard-travel/bringing-a-bike); High |
| Great Northern | No full-size bicycle at any time between Drayton Park and Moorgate. On trains south of Stevenage/Hertford North: no arrival into London 07:00–09:30 or departure from London 16:00–19:00. Separate Cambridge arrival restriction 07:45–08:45 from listed northern stations; Stevenage–Hertford North unrestricted. | No reservation. Staff/capacity discretion; no full-size bicycle on replacement buses. | [Great Northern](https://www.greatnorthernrail.com/travel-information/on-board/bringing-a-bike); High |
| Southern | Weekdays excluding public holidays: restrictions on trains due to arrive at London, Brighton or Kensington Olympia 07:00–10:00 and depart 16:00–19:00, with journey-area exceptions shown on the operator map. Extra East Coastway summer/event restrictions may apply. | No booking. Staff/capacity discretion; no full-size bicycle on replacement buses. | [Southern](https://www.southernrailway.com/travel-information/onboard-travel/bringing-a-bike); High, but map geometry must be transcribed |
| Gatwick Express | Weekdays: no full-size bicycle on trains due to arrive London Victoria 07:00–10:00 or leave Victoria 16:00–19:00. Allowed weekends/public holidays, subject to space. | No booking. Staff/capacity discretion; no full-size bicycle on replacement buses. | [Gatwick Express](https://www.gatwickexpress.com/travel-information/onboard-travel/bringing-a-bike); High |
| Southeastern | Weekdays: no regular bicycle on peak services between London and Ashford International (High Speed), Gillingham, Hayes, Otford or Tonbridge—trains arriving London 07:00–09:59 or leaving 16:00–18:59. | No booking; at least two spaces stated, but staff/crowding can prevent carriage. | [Southeastern](https://www.southeasternrailway.co.uk/travel-information/on-board-the-train/cycles); High |
| South Western Railway | No bicycle on/off trains due to arrive Waterloo 07:15–10:00 or leave 16:45–19:00. Additional Hounslow/Clapham/Feltham-area restrictions apply to services due to leave Clapham Junction 07:45–09:00. The operator publishes a restriction-area map. | Waterloo–Salisbury/Exeter services require a reservation at least 24 hours ahead; capacity depends on rolling stock. Staff can refuse; no full-size bicycle on replacement buses. | [SWR](https://retailhub.southwesternrailway.com/travelling-with-us/travelling-with-a-bike); High, but map geometry/rolling stock need data |
| c2c | Weekdays: no full-size bicycle on services arriving Fenchurch Street 07:14–09:30 or leaving 16:30–18:35. | No reservation. Tandems/tricycles prohibited; no full-size bicycle on replacement buses. | [c2c](https://www.c2c-online.co.uk/stations-and-services/onboard-experience/advice-for-cyclists/); High |
| Greater Anglia | Weekdays: no full-size bicycle on trains arriving Cambridge 07:45–08:45, Liverpool Street 07:45–09:45, or Stratford in that morning window; nor trains leaving Liverpool Street/Stratford 16:30–18:30. Stansted Express bans full-size bicycles at all times. Intercity reservation can create a stated exception. | Intercity reservations; capacity varies by fleet. No full-size bicycle on replacement buses. | [Greater Anglia](https://www.greateranglia.co.uk/travel-information/your-journey/cycling); High |
| Chiltern Railways | Weekdays: a bicycle may not be on any part of a train arriving Marylebone, Oxford or Birmingham Moor Street 07:45–10:00 or leaving 16:30–19:30. Restricted trains are marked in the timetable. | Space/staff discretion; no full-size bicycle on replacement buses. | [Chiltern](https://www.chilternrailways.co.uk/getting-to-and-from-our-stations/cycling); High |
| Great Western Railway | Unreserved bicycles cannot travel on services arriving Paddington 07:30–09:30 or leaving 16:00–19:00; a reservation can override that wording. Some IET/Night Riviera services require reservations. | Reservation availability is part of eligibility, not merely advice. No full-size bicycle on replacement buses. | [GWR](https://www.gwr.com/travelling-with-us/on-our-trains/bringing-your-bike), [2025 cycle guide (PDF)](https://www.gwr.com/-/media/gwr-sc-website/files/travelling-with-us/on-our-trains/bringing-your-bike/Cycling-by-Train-2025-v8.pdf); High |
| London Northwestern Railway | Weekdays excluding public holidays: no full-size bicycle on a train arriving Euston 07:00–09:59 or departing 16:00–18:59. | No reservation. Tandems, tricycles, trailers and cargo bicycles prohibited. | [LNR](https://www.londonnorthwesternrailway.co.uk/travel-information/onboard-facilities/cycle-spaces); High |
| East Midlands Railway | EMR Connect: no full-size bicycle on a train arriving St Pancras before 10:00 or departing 16:00–19:00 on weekdays. Intercity policy differs. | Intercity reservations recommended; maximum two stated and no same-day reservation. | [EMR](https://www.eastmidlandsrailway.co.uk/trains-stations/on-board-the-train/bikes-on-trains); High |
| Heathrow Express | Weekdays: no full-size bicycle on departures from Heathrow Central 06:30–10:00 or from Paddington 16:30–19:00. No time restriction weekends/public holidays. | No reservation. | [Heathrow Express](https://www.heathrowexpress.com/en-us/bike-scooter-information); High |
| Avanti West Coast | No stated peak-time restriction, but full-size bicycles require a reservation on every service. | Mandatory reservation; no full-size bicycle on replacement buses. | [Avanti](https://www.avantiwestcoast.co.uk/onboard/bikes); High; page states update 2026-06-10 |
| LNER | Non-folding bicycle requires a reservation; no peak window is stated on the linked policy. | Mandatory reservation; space-limited. | [LNER](https://www.lner.co.uk/support/on-board-faq/luggage/); High for stated rule, unknown for unlisted edge cases |
| Grand Central | Two spaces are stated; book at least 24 hours ahead. | Advance reservation. | [Grand Central](https://www.grandcentralrail.com/travelling-with-gc/on-board/cyclists-luggage); High |
| Hull Trains | Full-size bicycle requires an advance reservation. | Mandatory advance reservation; no full-size bicycle on replacement buses. | [Hull Trains](https://www.hulltrains.co.uk/travel-information/travelling-with-a-bike); High |
| Lumo | Non-folding bicycles are not carried. | Not reservable. | [Lumo customer charter](https://www.lumo.co.uk/help/customer-charter); High |

CrossCountry, Transport for Wales, Caledonian Sleeper, international trains and exceptional diversions are outside this first London-focused inventory. A nationwide product must add every operator before claiming UK coverage.

### Common National Rail exceptions

- A restriction may use the train's scheduled arrival/departure/pass time at a terminal, not the rider's boarding time. Chiltern's “at any point on the train” and SWR's “on or off” wording show why a simple leg-departure test is unsafe.
- A reservation may be mandatory, may override a peak restriction, or may only be recommended. A routing engine cannot treat those states as equivalent. It also needs an “availability not checked” state if it cannot transact with a reservation system.
- Published space counts are not guarantees. Staff can refuse a bicycle because of crowding, safety, disruption or priority use of the space.
- National Rail says full-size bicycles generally cannot be carried on rail-replacement buses. A replacement-service mode change should invalidate or sharply warn an otherwise legal route.
- Trailers, tandems, tricycles, cargo cycles and oversized cycles frequently have separate prohibitions. The first release should explicitly say which bicycle classes it supports.
- Major events and short-lived restrictions are not consistently represented in static operator policy pages. These require disruption notices, operator updates or a manual operational override.

## Human-readable rules versus machine-readable data

| Need | Human-readable authority | Machine-readable candidate | What is actually established | Gap/risk |
|---|---|---|---|---|
| TfL bicycle permission | TfL customer page, map and Conditions of Carriage | TfL Journey Planner accepts a cycle preference including taking a cycle on public transport | The API can be evaluated as an itinerary candidate; the public metadata inspected does not document a bicycle-rule object or return rule provenance. | Do not treat an opaque journey result as the authoritative rule store. Regression-test it against curated rules. |
| National Rail bicycle permission | National Rail Conditions plus each operator policy | RTJP `JourneyCyclePolicy` / `TOCCyclePolicy` | Official RTJP docs include `cycleAllowed`, `typesOfCycle`, `reservationRequired`, `numberOfCycleSpaces` and prose `policyDescription`, scoped by operator/board/alight/time. | Formal licence/cost recovery; current coverage, semantics, freshness and operator consistency are unproven until a credentialed spike. Important detail may remain prose. |
| TfL planned services | TfL timetable/open-data documentation | Timetable feed and Journey Planner API | Standard timetables cover Tube, bus, DLR, tram, cable car and river; the published feed inventory says a seven-day update cycle and excludes engineering works. | Feed download/registration and Elizabeth/Overground/National Rail boundary coverage must be tested. |
| National Rail planned services | Network Rail Working Timetable | Network Rail Schedule (CIF/ITPS extract); RTJP schedules | Schedule records carry train identity, operating dates/days and ordered locations/times. | Network Rail account and terms; STP overlays and bank-holiday logic must be applied correctly. |
| National Rail live service | National Rail customer information | Darwin JSON APIs/push feeds | Predictions, platforms, delay estimates, cancellations and schedule changes are documented. | This is operational state, not a complete topology or bicycle-rule feed; RDM migration is current risk. |
| Stations/topology | TfL accessibility/station pages and National Rail station pages | TfL StopPoint/station topology; National Rail Knowledgebase station data | TfL documents entrances, concourses, ticket halls, platforms and interchanges; Knowledgebase has station/facility data. | Accessibility does not prove bicycle traversability. Identifier reconciliation is required. |
| Disruptions | TfL/National Rail service notices | TfL line/status and lift feeds; Darwin; NRE disruption feeds | Useful for closures, cancellations, lift outages and engineering changes. | A cancellation can be detected; replacement-bus bicycle acceptance often cannot be inferred without explicit mode/notice parsing. |

## Data-source inventory, access, terms and freshness

### TfL

| Source | Coverage/use | Access and freshness | Terms/limitations |
|---|---|---|---|
| [TfL open-data inventory](https://tfl.gov.uk/info-for/open-data-users/our-open-data) | Journey Planner timetable feed; station locations/facilities; Stop Structure topology; live departures/status; lift disruptions | Some downloads require registration. Inventory states daily station/facility updates, seven-day standard timetable updates, 30-second live Tube departures/status, and topology/lift feeds. | Timetable feed excludes engineering works; separate disruption overlay is required. Feed-specific behavior must be sampled. |
| [TfL Unified API](https://api.tfl.gov.uk/) and [developer portal](https://api-portal.tfl.gov.uk/) | Journey, Line, StopPoint, accessibility and live status endpoints | Anonymous access is documented at 50 requests/minute; registered subscription 500/minute. | Rate-limit and cache. Availability/continued supply are not guaranteed. |
| [Journey mode metadata](https://api.tfl.gov.uk/Journey/Meta/Modes) | Enumerates planner modes including Tube, Overground, Elizabeth line, DLR and National Rail | Public JSON; observed 2026-08-09. | Mode presence is not proof of bicycle-rule coverage. |
| [StopPoint category metadata](https://api.tfl.gov.uk/StopPoint/Meta/Categories) | Documents facility/accessibility category keys such as lifts, escalators, gates and bridges | Public JSON; observed 2026-08-09. | No documented bicycle-carriage category was present. Absence in metadata does not prove absence from every internal TfL system. |
| [TfL Transport Data Service terms](https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service) | Licence for TfL open transport data | Based on OGL 2.0; worldwide, royalty-free reuse including adaptation and commercial combination | Requires “Powered by TfL Open Data” plus applicable Ordnance Survey/Geomni attribution. Data is as-is; supply and licence terms can change. Do not imply official status. TfL maps/branding may have separate rights. |

The April 2026 TfL bicycle map says online maps are for personal use and refers commercial users to map licensing. Cutline should encode facts from the rules and link to the map; it should not ship a copied TfL map graphic under an assumption that the transport-data licence covers it.

### Network Rail

| Source | Coverage/use | Access and freshness | Terms/limitations |
|---|---|---|---|
| [Network Rail open-data feeds](https://www.networkrail.co.uk/who-we-are/transparency-and-ethics/transparency/open-data-feeds/) | Schedule, movement and infrastructure feeds | Account required. Network Rail states access is first-come-first-served and may be limited to 1,000 users. | Terms may change; data is not guaranteed continuously available; reuse must not imply official status. |
| [Working Timetable](https://www.networkrail.co.uk/industry-and-commercial/the-timetable/) | Published long-term train and other rail movements, including passing times and train identifiers | Periodic timetable publications | Human/PDF reference, not the preferred routing ingestion path. It is useful for validating schedule interpretation. |
| Network Rail Schedule feed | ITPS/CIF planned services: train UID, date range, operating days, STP indicator and ordered timing locations | Official feed; technical details are linked by Network Rail through the [Open Rail Data Wiki Schedule page](https://wiki.openraildata.com/index.php/SCHEDULE). Full/update extracts are published on stated cycles and late VSTP schedules arrive separately. | The wiki is community technical documentation linked from the official service, not a contractual source. Validate actual files and overlay precedence. |
| [Catalogue of Railway Code Systems (PDF)](https://www.networkrail.co.uk/wp-content/uploads/2021/04/Catalogue-of-Railway-Code-Systems.pdf) | Official context for CIF and railway identifiers | Document states CIF output is generated nightly | Identifier meaning and mappings still require concrete tests against current feed products. |

### Rail Delivery Group / National Rail Enquiries

| Source | Coverage/use | Access and freshness | Terms/limitations |
|---|---|---|---|
| [National Rail developer overview](https://www.nationalrail.co.uk/developers/) | Entry point for Darwin, Knowledgebase, OJP/RTJP and disruptions | Product-specific registration/access | Products have different licences; do not assume the whole catalogue is open. |
| [Darwin data feeds](https://www.nationalrail.co.uk/developers/darwin-data-feeds/) | Real-time train predictions, platform changes, cancellations, delays and schedule changes | JSON APIs and push feeds via Rail Data Marketplace; registration required. Push is described as free; SOAP is charged above five million requests per four-week period. | NRE Open Government Licence/attribution applies where stated. No formal support. Not a bicycle-rule feed. |
| [Knowledgebase feeds](https://www.nationalrail.co.uk/developers/knowledgebase-data-feeds/) | Stations, facilities, TOCs, incidents and engineering information | RDM account; XML/JSON. Station data is described as daily; incidents/NSI consumption recommended every five minutes. | “Ticket restrictions” are fare restrictions, not bicycle carriage. Do not substitute them for operator bicycle policies. |
| [Online Journey Planner feeds](https://www.nationalrail.co.uk/developers/online-journey-planner-data-feeds/) | RTJP point-to-point/multi-leg planning and cycle-policy requests; separate disruption REST feed | Formal signed NRE licence for RTJP; cost-recovery charging. Disruption REST feed is described as OGL/free. | Batch setup and no formal support. Third-party ticketing has additional restrictions. |
| [RTJP User Guide (PDF)](https://assets.nationalrail.co.uk/e8xgegruud3g/3m5YtwK59MzarB8CVMstVB/96de4760db299cbb352787fbb6dbc44d/RTJP_User_Guidev2.pdf) | Documents `JourneyCyclePolicy`, `TOCCyclePolicy` and structured cycle fields | Requires RTJP access; examples in the guide are illustrative, not a current coverage audit | A credentialed request matrix is mandatory before architecture relies on these fields. Preserve returned prose and source timestamp. |
| [Usage Charging Document (PDF)](https://assets.nationalrail.co.uk/e8xgegruud3g/3aKkEQ1sNtS25lD6o0fZdT/7cee7bcc2bed18c090ff6735e8b10e88/Usage_Charging_Document_v04-01.pdf) | RTJP/Darwin SOAP charging and service parameters | Documents five-million-query threshold, cost per extra enquiry and a default hourly threshold | No guarantee of support, availability or data quality. Confirm current commercial terms during onboarding. |
| [Rail Data Marketplace](https://raildata.org.uk/) | Distribution point for open and restricted rail products | Account and product subscription | The [consumer platform agreement (PDF)](https://raildata.org.uk/download/RDM_PlatformAgreement_Consumer.pdf) says the publisher supplies each product licence and may set one-off, subscription or volume fees. Inspect every product's terms. |
| [National Rail open-data terms](https://opendata.nationalrail.co.uk/terms) | Legacy/current NRE open-data licence context | Registration and attribution requirements | Terms can change and time-sensitive information needs suitable timestamping. Confirm which terms attach to the selected RDM product. |

The [National Rail data-feed service](https://datafeeds.nationalrail.co.uk/) announced Darwin Evolution/Rail Data Marketplace migration and the 2026 shutdown of the older National Rail Data Portal. Because this research is dated August 2026, migration status and endpoint continuity are immediate integration risks, not future cleanup items.

## Proposed normalized rule model

A rule should be auditable to the exact source wording and evaluated against the train's calling pattern, not only the user's leg endpoints.

Minimum fields:

```text
rule_id
authority                  # TfL, National Rail condition, named operator
source_url
source_locator             # page heading / PDF section
source_checked_at
effective_from / effective_to / last_verified_at
confidence                 # authoritative, inferred, conflict, unknown
bicycle_class              # conventional, electric, folded, tandem, cargo, etc.
mode / operator / brand / service_product
geographic_scope           # line section, station set, route zone, interchange
direction                  # graph direction or toward/away from anchor
event_kind                 # board, alight, arrive, depart, pass, be_on_train, interchange
anchor_station
days                       # weekday/weekend/public holiday/date override
local_time_windows
permission                 # allow, prohibit, reservation_required, conditional, unknown
capacity_claim
staff_discretion
replacement_mode_policy
explanation_template
```

Evaluation should take a fully expanded itinerary and return a tri-state result per leg and transfer:

1. **Allowed:** no prohibiting rule and every necessary positive condition is established.
2. **Not allowed:** an authoritative rule matches the itinerary/service/bicycle.
3. **Unknown/conditional:** operator rule missing, product unresolved, reservation availability unchecked, replacement mode ambiguous, source conflict, or staff/capacity is decisive.

The UI explanation should identify the event that triggered the result—for example, “This train is scheduled to arrive at London Victoria at 08:41” rather than merely “peak hours.”

## Joining rule and service data

The likely pipeline is:

```text
TfL timetable/Journey + Network Rail Schedule
            ↓ normalize stops, operators, brands, calling patterns and local times
       planned itinerary graph
            ↓ apply versioned bicycle rules and interchange constraints
   allowed / prohibited / conditional
            ↓ overlay Darwin/TfL status, lift outages and replacements
        user-facing route + warning
```

The pre-Phase 4 validation must prove mappings among the identifiers encountered in TfL data, CRS/National Rail station data and Network Rail schedule timing points (including TIPLOC where used). Name matching is not acceptable as the primary join because aliases, complexes and multiple timing points create silent errors. Keep the publisher identifier, namespace, mapping provenance and validity dates.

## Material gaps and risks

| Risk/gap | Consequence | Phase 2 treatment |
|---|---|---|
| No demonstrated complete public TfL bicycle-rule schema | An API route may be correct but cannot explain or audit its decision | Curate TfL rules; compare representative results with Journey Planner's take-on-transport preference |
| RTJP cycle-policy access/coverage untested | A promising structured source may be unavailable, stale, incomplete or mostly prose | Obtain licence/credentials and run a cross-operator matrix before relying on it |
| Source conflicts or differing precision (TfL Bakerloo; DLR Bank wording) | Silent normalization can authorize a prohibited trip | Store both sources, apply conservative result, request publisher clarification |
| Operator map-based zones (Southern, SWR) | Text-only station rules can misclassify journeys | Transcribe versioned station/segment sets and test boundary stations; retain map source |
| Product/rolling-stock dependence | An operator-level rule is insufficient for Stansted Express, EMR Connect or varying capacity | Resolve service brand/product from timetable data; return unknown when unresolved |
| Reservation required or reservation overrides peak | Legal eligibility differs from bookable availability | Separate policy eligibility from live reservation availability; do not promise a space |
| Staff/crowding discretion | A lawful plan can fail at boarding | Present a non-guarantee warning and an alternate route; never label conditional capacity “guaranteed” |
| Engineering works/replacement buses | Static timetable can suggest an unusable bicycle route | Merge planned engineering and live mode changes; prohibit/warn for replacement bus legs |
| Lift outage/stairs/platform gap | A permitted rail route may be physically impractical | Separate carriage legality from station traversability and show both statuses |
| Public-holiday/timezone errors | Peak windows are applied on the wrong day or DST boundary | Use official England/Wales holidays and Europe/London zoned time; fixture-test boundaries |
| Publisher and licence change | Attribution, cost or access can change | Record product licence/version; cache within terms; schedule source review |
| RDM/Darwin migration during 2026 | Endpoint or product continuity may differ from documentation | Verify the current onboarding path and production endpoint now; avoid legacy-only integration |
| Manual policy staleness | A previously correct route becomes wrong | Store checked/effective dates, automated link/content-change alerts and a conservative expiry policy |

## Phase 2 validation plan and gate criteria

### Required spikes

1. **TfL journey/rule comparison.** Query at least one allowed and one prohibited itinerary for every TfL rail mode/exception family: a Tube section boundary, Overground counter-peak, each Elizabeth direction, DLR Bank, and a prohibited e-bike. Compare API outcomes with the curated evaluator and record unexplained differences.
2. **National Rail access proof.** Complete current RDM/NRE/Network Rail onboarding; retrieve one static schedule, one Darwin update and RTJP cycle-policy responses for at least Thameslink, Greater Anglia, SWR, GWR and one reservation-only intercity operator. Capture the returned fields, timestamps, licence and cost terms.
3. **Identifier proof.** Resolve and persist identifiers for at least Paddington, Liverpool Street, Stratford, Clapham Junction and a station complex with TfL/National Rail interchange. Demonstrate a calling-pattern join without name matching.
4. **Rule replay.** Build table-driven fixtures covering exact boundary minutes, both directions, pass-through events, weekends/public holidays, an entire-train prohibition, a service-product ban, mandatory reservation, reservation override, map-zone boundary, replacement bus and unknown operator.
5. **Freshness/override proof.** Apply a cancellation, platform change, engineering closure and lift outage to a planned itinerary without corrupting the underlying schedule/rule provenance.

### Pass criteria for this dimension of Phase 2

- A planned itinerary can be reconstructed with stable identifiers and its relevant arrival/departure/pass events.
- Every supported rule decision links to authority, source location and check/effective date.
- The engine represents `allowed`, `not_allowed` and `unknown/conditional`; it does not default unknown to allowed.
- All source-specific time semantics and public-holiday boundaries pass fixtures.
- Credentialed data access, licence/attribution, request limits, costs and current migration path are recorded from the actual subscribed products.
- The supported operator/mode/bicycle matrix is explicit in the product. Unsupported coverage is labeled, not implied.
- Live/disruption inputs can invalidate a route while leaving the original planned result auditable.

If the RTJP cycle fields prove current and consistent, they can become a valuable comparison/update signal and perhaps an authority for specific fields under the signed licence. They should not replace the manual provenance layer until the validation matrix shows they express the route-, event-, product- and reservation-level exceptions above.

## Recommended decision

Proceed to a narrow routing design and pre-Phase 4 validation using TfL plus a small set of contrasting National Rail operators (Thameslink, Greater Anglia, SWR and GWR are a useful semantic sample). Keep the implementation independent of a particular feed vendor through normalized schedules, identifiers and rule records. Do not claim production-ready London coverage until the credential/access and rule-replay checks pass.

This is enough evidence to continue architecture and prototyping. It is not enough evidence to ship a universal “bikes allowed” promise.
