# Routing benchmark: 9/9 passed

Ran 2026-11-14T21:00:26+00:00. Rules 2026-11-03. Timetable: Network Rail schedule extract 2026-11-14 (sequence 5290), 163695 London-area trains, day-specific to 2027-05-14; Tube and DLR from TfL Journey Planner per station pair.

## PASS stepney-home (2026-11-19T21:28, balanced)
Stepney Green, E1 -> Home, Holloway Road N7. 0.75 s, 18 TfL timetable calls, 1314 local journeys.
- ok: expect windrush 910GWCHAPEL/910GSHRDHST -> 910GHGHI/910GCNNB within 2: rank 2

Options:
1. cycle only, 25 min
2. Windrush Shoreditch High Street Rail Station 21:41 -> Canonbury Rail Station 21:50 | arrive 22:00, cycle 16 min, allowed, scheduled
3. Mildmay Homerton Rail Station 21:50 -> Canonbury Rail Station 21:56 | arrive 22:06, cycle 19 min, allowed, scheduled
4. Weaver Bethnal Green Rail Station 21:46 -> Hackney Downs Rail Station 21:52 | arrive 22:09, cycle 19 min, allowed, scheduled
5. District Stepney Green Underground Station 21:48 -> Whitechapel Underground Station 21:51; Windrush Whitechapel Rail Station 21:53 -> Canonbury Rail Station 22:05 | arrive 22:15, cycle 10 min, allowed, scheduled
6. District Stepney Green Underground Station 21:48 -> Whitechapel Underground Station 21:51; Windrush Whitechapel Rail Station 21:53 -> Highbury & Islington Rail Station 22:09 | arrive 22:17, cycle 8 min, allowed, scheduled

Not possible:
- Great Northern Essex Road Rail Station 21:52 -> Drayton Park Rail Station 21:56 | arrive 22:01, cycle 21 min, not_allowed, scheduled
- Elizabeth line Whitechapel 21:39 -> Liverpool Street Station 21:42; Northern Moorgate Underground Station 21:47 -> King's Cross St. Pancras Underground Station 21:53 | arrive 22:09, cycle 21 min, not_allowed, scheduled
- Windrush Shoreditch High Street Rail Station 21:41 -> Highbury & Islington Rail Station 21:54; Great Northern Highbury & Islington Rail Station 22:00 -> Essex Road Rail Station 22:02 | arrive 22:12, cycle 16 min, not_allowed, scheduled

## PASS holloway-hackney-offpeak (2026-11-18T11:00, balanced)
Holloway (Nag's Head) -> Hackney (Mare Street). 0.29 s, 7 TfL timetable calls, 1490 local journeys.
- ok: expect mildmay 910GHGHI -> 910GHACKNYC/910GHAKNYNM within 2: rank 1

Options:
1. Mildmay Highbury & Islington Rail Station 11:18 -> Hackney Central Rail Station 11:24 | arrive 11:27, cycle 11 min, allowed, scheduled
2. Mildmay Caledonian Road & Barnsbury Rail Station 11:31 -> Hackney Central Rail Station 11:40 | arrive 11:43, cycle 9 min, allowed, scheduled
3. Mildmay Canonbury Rail Station 11:50 -> Hackney Central Rail Station 11:54 | arrive 11:57, cycle 14 min, allowed, scheduled
4. Windrush Highbury & Islington Rail Station 11:17 -> Dalston Junction Rail Station 11:21 | arrive 11:29, cycle 15 min, allowed, scheduled
5. cycle only, 21 min
6. Mildmay Kentish Town West Rail Station 11:14 -> Hackney Central Rail Station 11:31 | arrive 11:34, cycle 12 min, allowed, scheduled

Not possible:
- Great Northern Drayton Park Rail Station 11:13 -> Highbury & Islington Rail Station 11:14; Windrush Highbury & Islington Rail Station 11:26 -> Dalston Junction Rail Station 11:30 | arrive 11:38, cycle 15 min, not_allowed, scheduled
- Victoria King's Cross St. Pancras Underground Station 11:25 -> Highbury & Islington Underground Station 11:28; Mildmay Highbury & Islington Rail Station 11:34 -> Hackney Central Rail Station 11:40 | arrive 11:43, cycle 15 min, not_allowed, scheduled
- Great Northern Drayton Park Rail Station 11:28 -> Highbury & Islington Rail Station 11:29; Mildmay Highbury & Islington Rail Station 11:34 -> Hackney Central Rail Station 11:40 | arrive 11:43, cycle 10 min, not_allowed, scheduled

## PASS holloway-hackney-peak (2026-11-18T08:15, least_cycling)
Holloway (Nag's Head) -> Hackney (Mare Street). 0.2 s, 7 TfL timetable calls, 1219 local journeys.
- ok: never offer {'line': 'mildmay', 'depart_before': '09:30'}

Options:
1. cycle only, 21 min

Not possible:
- Mildmay Caledonian Road & Barnsbury Rail Station 08:25 -> Hackney Central Rail Station 08:35 | arrive 08:38, cycle 9 min, not_allowed, scheduled
- Mildmay Camden Road Rail Station 08:27 -> Hackney Central Rail Station 08:40 | arrive 08:43, cycle 11 min, not_allowed, scheduled
- Windrush Highbury & Islington Rail Station 08:32 -> Dalston Junction Rail Station 08:36 | arrive 08:44, cycle 15 min, not_allowed, scheduled

## PASS holloway-stratford (2026-11-18T11:00, least_cycling)
Holloway (Nag's Head) -> Stratford (Westfield). 0.13 s, 18 TfL timetable calls, 589 local journeys.
- ok: expect mildmay 910GHGHI/910GCLDNNRB/910GCNNB -> 910GSTFD/910GHACKNYW within 2: rank 1

Options:
1. Mildmay Caledonian Road & Barnsbury Rail Station 11:15 -> Hackney Wick Rail Station 11:28 | arrive 11:36, cycle 14 min, allowed, scheduled
2. Mildmay Caledonian Road & Barnsbury Rail Station 11:31 -> Stratford (London) Rail Station 11:49; DLR Stratford DLR Station 11:55 -> Stratford International DLR Station 11:58 | arrive 12:04, cycle 11 min, allowed, scheduled
3. Mildmay Highbury & Islington Rail Station 12:18 -> Hackney Wick Rail Station 12:28 | arrive 12:36, cycle 15 min, allowed, scheduled
4. Mildmay Highbury & Islington Rail Station 11:25 -> Stratford (London) Rail Station 11:39; DLR Stratford DLR Station 11:45 -> Stratford International DLR Station 11:48 | arrive 11:54, cycle 13 min, allowed, scheduled
5. Mildmay Camden Road Rail Station 11:28 -> Stratford (London) Rail Station 11:49; DLR Stratford DLR Station 11:55 -> Stratford International DLR Station 11:58 | arrive 12:04, cycle 13 min, allowed, scheduled
6. Mildmay Kentish Town West Rail Station 11:14 -> Hackney Wick Rail Station 11:35 | arrive 11:43, cycle 16 min, allowed, scheduled

Not possible:
- Metropolitan King's Cross St. Pancras Underground Station 11:17 -> Liverpool Street Underground Station 11:25; Central Liverpool Street Underground Station 11:29 -> Mile End Underground Station 11:34 | arrive 11:52, cycle 30 min, not_allowed, scheduled
- Great Northern Drayton Park Rail Station 11:28 -> Highbury & Islington Rail Station 11:29; Mildmay Highbury & Islington Rail Station 11:34 -> Hackney Wick Rail Station 11:44 | arrive 11:52, cycle 15 min, not_allowed, scheduled
- Circle King's Cross St. Pancras Underground Station 11:19 -> Liverpool Street Underground Station 11:28; Central Liverpool Street Underground Station 11:31 -> Mile End Underground Station 11:37 | arrive 11:55, cycle 30 min, not_allowed, scheduled

## PASS holloway-richmond-saturday (2026-11-21T10:00, least_cycling)
Holloway (Nag's Head) -> Richmond (town centre). 0.1 s, 14 TfL timetable calls, 146 local journeys.
- ok: expect mildmay 910GHGHI/910GCLDNNRB/910GCMDNRD -> 910GRICHMND within 3: rank 1

Options:
1. Mildmay Caledonian Road & Barnsbury Rail Station 10:16 -> Richmond (London) Rail Station 11:01 | arrive 11:05, cycle 9 min, allowed, scheduled
2. Thameslink Kentish Town Rail Station 10:38 -> West Hampstead Thameslink Rail Station 10:43; Mildmay West Hampstead Rail Station 11:03 -> Richmond (London) Rail Station 11:31 | arrive 11:35, cycle 11 min, not_guaranteed, scheduled
3. Suffragette Upper Holloway Rail Station 10:38 -> Gospel Oak Rail Station 10:44; Mildmay Gospel Oak Rail Station 10:56 -> Richmond (London) Rail Station 11:31 | arrive 11:35, cycle 12 min, allowed, scheduled
4. Mildmay Canonbury Rail Station 11:11 -> Richmond (London) Rail Station 12:01 | arrive 12:05, cycle 15 min, allowed, scheduled
5. Thameslink London St Pancras International LL Rail Station 10:21 -> West Hampstead Thameslink Rail Station 10:29; Mildmay West Hampstead Rail Station 10:48 -> Richmond (London) Rail Station 11:17 | arrive 11:21, cycle 14 min, not_guaranteed, scheduled
6. District Blackfriars Underground Station 10:36 -> Richmond Underground Station 11:13 | arrive 11:17, cycle 22 min, allowed, scheduled

Not possible:
- Victoria Highbury & Islington Underground Station 10:18 -> Victoria Underground Station 10:30; District Victoria Underground Station 10:34 -> Richmond Underground Station 11:04 | arrive 11:08, cycle 11 min, not_allowed, scheduled
- Victoria King's Cross St. Pancras Underground Station 10:21 -> Victoria Underground Station 10:30; District Victoria Underground Station 10:34 -> Richmond Underground Station 11:04 | arrive 11:08, cycle 14 min, not_allowed, scheduled
- Northern Kentish Town Underground Station 10:25 -> Waterloo Underground Station 10:40; South Western Railway London Waterloo Rail Station 10:48 -> Richmond (London) Rail Station 11:09 | arrive 11:13, cycle 11 min, not_allowed, scheduled

## PASS holloway-hernehill (2026-11-18T11:00, least_cycling)
Holloway (Nag's Head) -> Herne Hill. 0.1 s, 12 TfL timetable calls, 680 local journeys.
- ok: expect thameslink 910GKNTSHTN/910GSTPXBOX/910GFRNDNLT -> 910GHERNEH within 3: rank 1

Options:
1. Thameslink Kentish Town Rail Station 11:22 -> Herne Hill Rail Station 11:49 | arrive 11:53, cycle 11 min, not_guaranteed, scheduled
2. Mildmay Caledonian Road & Barnsbury Rail Station 11:23 -> West Hampstead Rail Station 11:38; Thameslink West Hampstead Thameslink Rail Station 11:47 -> Herne Hill Rail Station 12:19 | arrive 12:23, cycle 9 min, not_guaranteed, scheduled
3. Mildmay Kentish Town West Rail Station 11:13 -> West Hampstead Rail Station 11:23; Thameslink West Hampstead Thameslink Rail Station 11:32 -> Herne Hill Rail Station 12:04 | arrive 12:08, cycle 12 min, not_guaranteed, scheduled
4. Mildmay Camden Road Rail Station 11:37 -> West Hampstead Rail Station 11:48; Thameslink West Hampstead Thameslink Rail Station 12:02 -> Herne Hill Rail Station 12:34 | arrive 12:38, cycle 11 min, not_guaranteed, scheduled
5. Thameslink Finsbury Park Rail Station 11:39 -> London St Pancras International LL Rail Station 11:46; Thameslink London St Pancras International LL Rail Station 11:57 -> Herne Hill Rail Station 12:19 | arrive 12:23, cycle 13 min, not_guaranteed, scheduled
6. Hammersmith & City King's Cross St. Pancras Underground Station 11:24 -> Farringdon Underground Station 11:27; Thameslink Farringdon Rail Station 11:32 -> Herne Hill Rail Station 11:49 | arrive 11:53, cycle 16 min, not_guaranteed, scheduled

Not possible:
- Northern King's Cross St. Pancras Underground Station 11:26 -> Elephant & Castle Underground Station 11:40; Thameslink Elephant & Castle Rail Station 11:50 -> Denmark Hill Rail Station 11:57 | arrive 12:08, cycle 23 min, not_allowed, scheduled
- Victoria King's Cross St. Pancras Underground Station 11:40 -> Victoria Underground Station 11:48; Southeastern London Victoria Rail Station 11:59 -> Denmark Hill Rail Station 12:08 | arrive 12:19, cycle 23 min, not_allowed, scheduled
- Great Northern Drayton Park Rail Station 11:13 -> Highbury & Islington Rail Station 11:14; Windrush Highbury & Islington Rail Station 11:26 -> Honor Oak Park Rail Station 11:59 | arrive 12:20, cycle 27 min, not_allowed, scheduled

## PASS holloway-millhill-evening-peak (2026-11-18T17:30, least_cycling)
Holloway (Nag's Head) -> Mill Hill Broadway. 0.04 s, 12 TfL timetable calls, 58 local journeys.
- ok: never offer {'line': 'thameslink', 'board': ['910GKNTSHTN', '910GWHMPSTM', '910GSTPXBOX'], 'depart_before': '19:00'}

Options:
1. Great Northern Finsbury Park Rail Station 18:47 -> London King's Cross Rail Station 18:53; Thameslink London St Pancras International LL Rail Station 19:18 -> Mill Hill Broadway Rail Station 19:38 | arrive 19:40, cycle 12 min, not_guaranteed, scheduled
2. cycle only, 50 min

Not possible:
- Northern Kentish Town Underground Station 17:48 -> Camden Town Underground Station 17:50; Northern Camden Town Underground Station 17:55 -> Burnt Oak Underground Station 18:15 | arrive 18:24, cycle 15 min, not_allowed, scheduled
- Victoria Highbury & Islington Underground Station 17:43 -> Euston Underground Station 17:47; Northern Euston Underground Station 17:51 -> Burnt Oak Underground Station 18:15 | arrive 18:24, cycle 16 min, not_allowed, scheduled
- Great Northern Finsbury Park Rail Station 17:46 -> London King's Cross Rail Station 17:52; Thameslink London St Pancras International LL Rail Station 18:03 -> Mill Hill Broadway Rail Station 18:23 | arrive 18:25, cycle 12 min, not_allowed, scheduled

## PASS city-walthamstow-counterpeak (2026-11-18T08:00, least_cycling)
City (Liverpool Street) -> Walthamstow Central. 0.1 s, 15 TfL timetable calls, 270 local journeys.
- ok: expect weaver 910GLIVST -> 910GWLTWCEN within 2: rank 1

Options:
1. Weaver London Liverpool Street Rail Station 08:16 -> Walthamstow Central Rail Station 08:31 | arrive 08:33, cycle 1 min, allowed, scheduled
2. Weaver Cambridge Heath (London) Rail Station 08:24 -> Hackney Downs Rail Station 08:28; Weaver Hackney Downs Rail Station 08:38 -> Walthamstow Central Rail Station 08:46 | arrive 08:48, cycle 11 min, allowed, scheduled
3. Weaver London Liverpool Street Rail Station 08:13 -> Seven Sisters Rail Station 08:31 | arrive 08:50, cycle 19 min, allowed, scheduled
4. Elizabeth line Whitechapel 08:14 -> Maryland Rail Station 08:22 | arrive 08:42, cycle 27 min, allowed, scheduled
5. cycle only, 37 min

Not possible:
- Central Bank Underground Station 08:08 -> Liverpool Street Underground Station 08:10; Weaver London Liverpool Street Rail Station 08:16 -> Walthamstow Central Rail Station 08:31 | arrive 08:33, cycle 5 min, not_allowed, scheduled
- Metropolitan Moorgate Underground Station 08:09 -> King's Cross St. Pancras Underground Station 08:15; Victoria King's Cross St. Pancras Underground Station 08:21 -> Walthamstow Central Underground Station 08:35 | arrive 08:37, cycle 5 min, not_allowed, scheduled
- Elizabeth line Liverpool Street 08:07 -> Maryland Rail Station 08:17 | arrive 08:37, cycle 21 min, not_allowed, scheduled

## PASS walthamstow-city-peak (2026-11-18T08:00, least_cycling)
Walthamstow Central -> City (Liverpool Street). 0.14 s, 16 TfL timetable calls, 535 local journeys.
- ok: never offer {'line': 'weaver', 'alight': '910GLIVST', 'depart_before': '09:15'}

Options:
1. cycle only, 38 min

Not possible:
- Victoria Walthamstow Central Underground Station 08:05 -> Highbury & Islington Underground Station 08:18; Great Northern Highbury & Islington Rail Station 08:20 -> Moorgate Rail Station 08:28 | arrive 08:32, cycle 3 min, not_allowed, scheduled
- Elizabeth line Maryland Rail Station 08:22 -> Liverpool Street 08:34 | arrive 08:38, cycle 21 min, not_allowed, scheduled
- Weaver Walthamstow Central Rail Station 08:19 -> London Liverpool Street Rail Station 08:38 | arrive 08:41, cycle 1 min, not_allowed, scheduled
