# ADR 0010: A local timetable in layers, with TfL's planner as a backup

- **Status:** Accepted
- **Date:** 2026-11-14

## Context

The engine asked TfL's Journey Planner about every station pair: up to 18 calls per
plan, 1–2 s each. Only a sample of the pairs could be asked, so good routes were
missed when the budget ran out. The owner's Stepney Green → Home trip (12 Nov) had a
Windrush train from Whitechapel that Citymapper showed and Cutline did not. TfL's
planner also gives no train identity and no times at stations outside the rider's leg,
so bike rules anchored at a station (Thameslink "arriving in central London",
Liverpool Street, King's Cross) often ended up "unknown".

Trains are stable: run times between stations barely change, and frequencies hold for
months. National Rail changes its timetable twice a year, and the schedule file says
when. Rail Data Marketplace access (2026-11-14) gives Network Rail's full schedule.

## Decision

Plan from local data in layers, getting more precise only where it pays:

| Layer | Source | Used for |
| --- | --- | --- |
| 1. Day's timetable | Network Rail schedule extract (NWR Schedule, full JSON), for National Rail, Overground and the Elizabeth line. TfL's typical Tube and DLR timetables (`Line/{id}/Timetable`, weekly). | Every plan: all nearby station pairs at once, up to one change. Real departures, train identity, times at every station. |
| 0. Typical timetable | The same files, using the same weekday's trains | Dates after the schedule's last full week. Legs are marked *estimated*. |
| 2. Planned changes | NR short-term overlays and cancellations, already in the day's timetable. TfL's announced statuses for the date (`Line/{ids}/Status/{from}/to/{to}`). | Plans beyond the live window. A Tube or DLR leg inside a closed section moves to "not possible" with the reason. Other statuses are warnings. |
| 3. Live | National Rail's live departure board (Darwin, Rail Data Marketplace's Live Departure Board API) for National Rail, Overground and Elizabeth line trains. TfL arrivals for the Tube and DLR, and as the fallback. | The top three options leaving within the hour. Each train gets its expected time and platform, and warnings for a delay or a tight change. A cancelled train (or one that will not stop where the rider gets off) moves the option to "not possible" with the reason. A train is reported missing only when the feed lists the same operator's other trains but not this one. |

Details:

- `engine/cutline/timetable.py` builds a compact store
  (`cutline timetable build`, about 30 s) of trains that call at two or more stations
  within 40 km of central London. A rail station's NaPTAN id is `910G` + a TIPLOC.
  Other TIPLOCs for the same station (platform groups such as `HIGHBYA`, `LNDNBDE`)
  are joined by STANOX or by timetable name.
- The day's trains are found once per date and cached. Overnight trains from the
  previous day are included. The search boards only lines the rules could ever allow
  there (`may_permit`). Every result still goes through the full rule evaluation.
  Changes allow 5 min at the same station, or 6 min plus walking time to a separate
  station record within 350 m.
- Legs keep the train's whole run (`TransitLeg.calls`). Rules anchored at a station
  use the train's real time there. Any anchor call inside the window counts, because
  the operators say "any central London station".
- Results are pruned before the rules run. A one-change journey that saves nothing over
  a direct train leaving within 10 minutes is dropped. Each route keeps four departures.
  Same-train variants (boarding or leaving one stop along) collapse to the better card.
- TfL's Journey Planner is only asked about station pairs the local timetable does
  not cover. With both stores loaded, that is none. It stays as a backup for when a
  store is missing, and as the comparator (`compare_with_tfl`).
- Lines with no rule coverage (Southern, Southeastern and the like) are not searched
  locally. Adding them to the rule pack makes them searchable.
- The routing benchmark (`benchmarks/trips.json`, `cutline bench`, the `run_benchmark`
  op) records every miss a rider reports. It measures each change to the engine.

## Consequences

- With both stores loaded, plans make no timetable calls: 0.1–1 s per benchmark trip
  (was 3–9 s with 7–18 calls). The benchmark passes 9 of 9 (7 of 9 before).
- Train UIDs, headcodes, platforms, STP indicators and the extract's sequence number
  are kept in each leg's provenance.
- The schedule extract goes stale. Short-term overlays for planned works arrive daily.
  For now, the extract is downloaded by hand or by the agent from the Rail Data
  Marketplace portal, through the portal's own undocumented API, which is fine for
  development. `timetable_status` shows the extract date. Production needs RDM's push
  delivery to a bucket or SFTP, plus the daily update files.
- Tube and DLR timetables are typical, not date-specific. Layer 2 covers announced
  closures, but only by parsing TfL's text ("no service between A and B").
- Live trains (added 2026-11-14): Darwin matches a train by its scheduled departure,
  because Darwin and the schedule extract share the same timetable. Each check is one
  call to the boarding station's board, filtered to trains calling where the rider gets
  off. TfL's Overground predictions proved unreliable (on 14 Nov they had no real
  Windrush trains at Highbury & Islington), so TfL's feed is used for Overground and
  Elizabeth line trains only when Darwin is unavailable. The licence asks for
  attribution to National Rail; the route screen credits it.
