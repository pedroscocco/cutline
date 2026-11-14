# Routing benchmark: 7/9 passed

Ran 2026-11-14T20:48:33+00:00. Rules 2026-11-03. Timetable: TfL Journey Planner, one call per station pair.

## FAIL stepney-home (2026-11-19T21:28, balanced)
Stepney Green, E1 -> Home, Holloway Road N7. 3.94 s, 18 TfL timetable calls, 0 local journeys.
- MISS: expect windrush 910GWCHAPEL -> 910GHGHI within 3: rank 4

Options:
1. cycle only, 25 min
2. Windrush Whitechapel Rail Station 21:46 -> Canonbury Rail Station 21:57 | arrive 22:07, cycle 14 min, allowed, scheduled
3. Windrush Shoreditch High Street Rail Station 21:41 -> Canonbury Rail Station 21:50 | arrive 22:00, cycle 16 min, allowed, scheduled
4. Windrush Whitechapel Rail Station 21:46 -> Highbury & Islington Rail Station 22:01 | arrive 22:09, cycle 13 min, allowed, scheduled
5. Windrush Shoreditch High Street Rail Station 21:41 -> Highbury & Islington Rail Station 21:54 | arrive 22:02, cycle 14 min, allowed, scheduled
6. Windrush Hoxton Rail Station 21:43 -> Canonbury Rail Station 21:50 | arrive 22:00, cycle 18 min, allowed, scheduled

Not possible:
- Elizabeth line Whitechapel 21:51 -> Liverpool Street Station 21:54; Great Northern Moorgate Rail Station 22:01 -> Drayton Park Rail Station 22:11 | arrive 22:16, cycle 8 min, not_allowed, scheduled

## PASS holloway-hackney-offpeak (2026-11-18T11:00, balanced)
Holloway (Nag's Head) -> Hackney (Mare Street). 2.97 s, 18 TfL timetable calls, 0 local journeys.
- ok: expect mildmay 910GHGHI -> 910GHACKNYC/910GHAKNYNM within 2: rank 1

Options:
1. Mildmay Highbury & Islington Rail Station 11:18 -> Hackney Central Rail Station 11:24 | arrive 11:27, cycle 11 min, allowed, scheduled
2. Mildmay Caledonian Road & Barnsbury Rail Station 11:15 -> Hackney Central Rail Station 11:24 | arrive 11:27, cycle 9 min, allowed, scheduled
3. Mildmay Canonbury Rail Station 11:19 -> Hackney Central Rail Station 11:24 | arrive 11:27, cycle 14 min, allowed, scheduled
4. Windrush Highbury & Islington Rail Station 11:17 -> Dalston Junction Rail Station 11:21 | arrive 11:29, cycle 15 min, allowed, scheduled
5. Mildmay Highbury & Islington Rail Station 11:18 -> Dalston Kingsland Rail Station 11:22 | arrive 11:30, cycle 15 min, allowed, scheduled
6. cycle only, 21 min

Not possible:
- Great Northern Drayton Park Rail Station 11:43 -> Highbury & Islington Rail Station 11:44; Mildmay Highbury & Islington Rail Station 11:52 -> Hackney Central Rail Station 11:58 | arrive 12:01, cycle 10 min, not_allowed, scheduled

## PASS holloway-hackney-peak (2026-11-18T08:15, least_cycling)
Holloway (Nag's Head) -> Hackney (Mare Street). 6.04 s, 20 TfL timetable calls, 0 local journeys.
- ok: never offer {'line': 'mildmay'}

Options:
1. cycle only, 21 min

Not possible:
- Mildmay Caledonian Road & Barnsbury Rail Station 08:25 -> Hackney Central Rail Station 08:35 | arrive 08:38, cycle 9 min, not_allowed, scheduled
- Mildmay Highbury & Islington Rail Station 08:28 -> Hackney Central Rail Station 08:35 | arrive 08:38, cycle 11 min, not_allowed, scheduled
- Mildmay Caledonian Road & Barnsbury Rail Station 08:25 -> Homerton Rail Station 08:37 | arrive 08:43, cycle 11 min, not_allowed, scheduled

## FAIL holloway-stratford (2026-11-18T11:00, least_cycling)
Holloway (Nag's Head) -> Stratford (Westfield). 8.9 s, 18 TfL timetable calls, 0 local journeys.
- MISS: expect mildmay 910GHGHI/910GCNNB -> 910GSTFD within 2: not found

Options:
1. Mildmay Caledonian Road & Barnsbury Rail Station 11:15 -> Hackney Wick Rail Station 11:28 | arrive 11:36, cycle 14 min, allowed, scheduled
2. Mildmay Caledonian Road & Barnsbury Rail Station 11:31 -> Stratford (London) Rail Station 11:49; DLR Stratford DLR Station 11:55 -> Stratford International DLR Station 11:58 | arrive 12:04, cycle 11 min, allowed, scheduled
3. Mildmay Highbury & Islington Rail Station 11:18 -> Hackney Wick Rail Station 11:28 | arrive 11:36, cycle 15 min, allowed, scheduled
4. Mildmay Camden Road Rail Station 11:12 -> Hackney Wick Rail Station 11:28 | arrive 11:36, cycle 15 min, allowed, scheduled
5. Mildmay Highbury & Islington Rail Station 11:25 -> Stratford (London) Rail Station 11:39; DLR Stratford DLR Station 11:45 -> Stratford International DLR Station 11:48 | arrive 11:54, cycle 13 min, allowed, scheduled
6. Mildmay Camden Road Rail Station 11:28 -> Stratford (London) Rail Station 11:49; DLR Stratford DLR Station 11:55 -> Stratford International DLR Station 11:58 | arrive 12:04, cycle 13 min, allowed, scheduled

Not possible:
- Great Northern Drayton Park Rail Station 11:28 -> Highbury & Islington Rail Station 11:29; Mildmay Highbury & Islington Rail Station 11:38 -> Hackney Wick Rail Station 11:48 | arrive 11:56, cycle 15 min, not_allowed, scheduled

## PASS holloway-richmond-saturday (2026-11-21T10:00, least_cycling)
Holloway (Nag's Head) -> Richmond (town centre). 3.13 s, 18 TfL timetable calls, 0 local journeys.
- ok: expect mildmay 910GHGHI/910GCLDNNRB/910GCMDNRD -> 910GRICHMND within 3: rank 1

Options:
1. Mildmay Caledonian Road & Barnsbury Rail Station 10:16 -> Richmond (London) Rail Station 11:01 | arrive 11:05, cycle 9 min, allowed, scheduled
2. Mildmay Camden Road Rail Station 10:21 -> Richmond (London) Rail Station 11:01 | arrive 11:05, cycle 11 min, allowed, scheduled
3. Mildmay Kentish Town West Rail Station 10:24 -> Richmond (London) Rail Station 11:01 | arrive 11:05, cycle 12 min, allowed, scheduled
4. Mildmay Gospel Oak Rail Station 10:26 -> Richmond (London) Rail Station 11:01 | arrive 11:05, cycle 13 min, allowed, scheduled
5. Suffragette Upper Holloway Rail Station 10:23 -> Gospel Oak Rail Station 10:29; Mildmay Gospel Oak Rail Station 10:42 -> Richmond (London) Rail Station 11:17 | arrive 11:21, cycle 12 min, allowed, scheduled
6. Mildmay Caledonian Road & Barnsbury Rail Station 10:16 -> Kew Gardens Rail Station 10:56 | arrive 11:07, cycle 17 min, allowed, scheduled

Not possible:
- Victoria Highbury & Islington Underground Station 10:18 -> Victoria Underground Station 10:30; District Victoria Underground Station 10:34 -> Richmond Underground Station 11:04 | arrive 11:08, cycle 11 min, not_allowed, scheduled
- Northern Kentish Town Underground Station 10:25 -> Waterloo Underground Station 10:40; South Western Railway London Waterloo Rail Station 10:48 -> Richmond (London) Rail Station 11:09 | arrive 11:13, cycle 11 min, not_allowed, scheduled
- Northern Archway Underground Station 10:28 -> Waterloo Underground Station 10:46; South Western Railway London Waterloo Rail Station 10:55 -> Richmond (London) Rail Station 11:14 | arrive 11:18, cycle 12 min, not_allowed, scheduled

## PASS holloway-hernehill (2026-11-18T11:00, least_cycling)
Holloway (Nag's Head) -> Herne Hill. 3.71 s, 18 TfL timetable calls, 0 local journeys.
- ok: expect thameslink 910GKNTSHTN/910GSTPXBOX/910GFRNDNLT -> 910GHERNEH within 3: rank 1

Options:
1. Thameslink Kentish Town Rail Station 11:22 -> Herne Hill Rail Station 11:49 | arrive 11:53, cycle 11 min, not_guaranteed, scheduled
2. Thameslink London St Pancras International Rail Station 11:27 -> Herne Hill Rail Station 11:49 | arrive 11:53, cycle 14 min, not_guaranteed, scheduled
3. Thameslink Kentish Town Rail Station 11:22 -> Loughborough Junction Rail Station 11:45 | arrive 11:54, cycle 16 min, not_guaranteed, scheduled
4. Mildmay Kentish Town West Rail Station 11:29 -> West Hampstead Rail Station 11:38; Thameslink West Hampstead Thameslink Rail Station 11:47 -> Herne Hill Rail Station 12:19 | arrive 12:23, cycle 12 min, not_guaranteed, scheduled
5. Thameslink Finsbury Park Rail Station 11:39 -> Farringdon Rail Station 11:51; Thameslink Farringdon Rail Station 12:02 -> Herne Hill Rail Station 12:19 | arrive 12:23, cycle 13 min, not_guaranteed, scheduled
6. Mildmay Gospel Oak Rail Station 11:47 -> West Hampstead Rail Station 11:53; Thameslink West Hampstead Thameslink Rail Station 12:02 -> Herne Hill Rail Station 12:34 | arrive 12:38, cycle 13 min, not_guaranteed, scheduled

Not possible:
- Victoria Highbury & Islington Underground Station 11:14 -> King's Cross St. Pancras Underground Station 11:17; Thameslink London St Pancras International Rail Station 11:27 -> Herne Hill Rail Station 11:49 | arrive 11:53, cycle 11 min, not_allowed, scheduled
- Victoria Highbury & Islington Underground Station 11:19 -> Victoria Underground Station 11:30; Southeastern London Victoria Rail Station 11:42 -> Herne Hill Rail Station 11:51 | arrive 11:55, cycle 11 min, not_allowed, scheduled
- Northern Archway Underground Station 11:25 -> Kentish Town Underground Station 11:28; Thameslink Kentish Town Rail Station 11:37 -> Herne Hill Rail Station 12:04 | arrive 12:08, cycle 12 min, not_allowed, scheduled

## PASS holloway-millhill-evening-peak (2026-11-18T17:30, least_cycling)
Holloway (Nag's Head) -> Mill Hill Broadway. 3.08 s, 18 TfL timetable calls, 0 local journeys.
- ok: never offer {'line': 'thameslink', 'board': ['910GKNTSHTN', '910GWHMPSTM', '910GSTPXBOX']}

Options:
1. cycle only, 50 min

Not possible:
- Thameslink Kentish Town Rail Station 17:53 -> Mill Hill Broadway Rail Station 18:08 | arrive 18:10, cycle 9 min, likely_not_allowed, scheduled
- Northern Archway Underground Station 17:57 -> Kentish Town Underground Station 18:00; Thameslink Kentish Town Rail Station 18:08 -> Mill Hill Broadway Rail Station 18:23 | arrive 18:25, cycle 10 min, not_allowed, scheduled
- Victoria Finsbury Park Underground Station 17:57 -> King's Cross St. Pancras Underground Station 18:02; Thameslink London St Pancras International Rail Station 18:13 -> Mill Hill Broadway Rail Station 18:29 | arrive 18:31, cycle 12 min, not_allowed, scheduled

## PASS city-walthamstow-counterpeak (2026-11-18T08:00, least_cycling)
City (Liverpool Street) -> Walthamstow Central. 3.74 s, 18 TfL timetable calls, 0 local journeys.
- ok: expect weaver 910GLIVST -> 910GWLTWCEN within 2: rank 1

Options:
1. Weaver London Liverpool Street Rail Station 08:16 -> Walthamstow Central Rail Station 08:31 | arrive 08:33, cycle 1 min, allowed, scheduled
2. Weaver London Liverpool Street Rail Station 08:16 -> St James Street (London) Rail Station 08:29 | arrive 08:34, cycle 5 min, allowed, scheduled
3. Weaver London Liverpool Street Rail Station 08:16 -> Wood Street Rail Station 08:34 | arrive 08:41, cycle 7 min, allowed, scheduled
4. cycle only, 37 min
5. Weaver Bethnal Green Rail Station 08:19 -> Walthamstow Central Rail Station 08:31 | arrive 08:33, cycle 10 min, uncertain, scheduled
6. Weaver Cambridge Heath (London) Rail Station 08:24 -> Hackney Downs Rail Station 08:28; Weaver Hackney Downs Rail Station 08:38 -> Walthamstow Central Rail Station 08:46 | arrive 08:48, cycle 11 min, uncertain, scheduled

Not possible:
- Greater Anglia London Liverpool Street Rail Station 08:05 -> Tottenham Hale Rail Station 08:17; Victoria Tottenham Hale Underground Station 08:23 -> Walthamstow Central Underground Station 08:27 | arrive 08:29, cycle 1 min, not_allowed, scheduled
- Central Bank Underground Station 08:08 -> Liverpool Street Underground Station 08:10; Weaver London Liverpool Street Rail Station 08:16 -> Walthamstow Central Rail Station 08:31 | arrive 08:33, cycle 5 min, not_allowed, scheduled
- Metropolitan Moorgate Underground Station 08:09 -> King's Cross St. Pancras Underground Station 08:15; Victoria King's Cross St. Pancras Underground Station 08:21 -> Walthamstow Central Underground Station 08:35 | arrive 08:37, cycle 5 min, not_allowed, scheduled

## PASS walthamstow-city-peak (2026-11-18T08:00, least_cycling)
Walthamstow Central -> City (Liverpool Street). 5.28 s, 20 TfL timetable calls, 0 local journeys.
- ok: never offer {'line': 'weaver'}

Options:
1. cycle only, 38 min

Not possible:
- Victoria Walthamstow Central Underground Station 08:05 -> Highbury & Islington Underground Station 08:18; Great Northern Highbury & Islington Rail Station 08:20 -> Moorgate Rail Station 08:28 | arrive 08:31, cycle 1 min, not_allowed, scheduled
- Weaver Walthamstow Central Rail Station 08:19 -> London Liverpool Street Rail Station 08:38 | arrive 08:41, cycle 1 min, not_allowed, scheduled
- Weaver St James Street (London) Rail Station 08:21 -> London Liverpool Street Rail Station 08:38 | arrive 08:41, cycle 5 min, not_allowed, scheduled
