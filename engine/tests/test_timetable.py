"""Local timetable: TIPLOC matching, journey search and exact anchor times."""

from datetime import date, datetime

from cutline import timetable as tt
from cutline.calendar import LONDON
from cutline.model import BikeClass, Decision

from .conftest import S, leg, stop


def _trip(uid, line, calls, mode="overground"):
    """calls: [(stop, 'HH:MM')]; arrival = departure."""
    m = [int(t[:2]) * 60 + int(t[3:]) for _, t in calls]
    return tt.Trip(uid, "P", mode, line, None, [c[0] for c in calls], m, m, [True] * len(calls),
                   [None] * len(calls), ("2026-05-17", "2026-12-12"))


def _day(trips):
    by_stop = {}
    for i, t in enumerate(trips):
        for p, sid in enumerate(t.stops[:-1]):
            by_stop.setdefault(sid, []).append((t.dep[p], i, p))
    for v in by_stop.values():
        v.sort()
    return tt.Day(date(2026, 11, 4), trips, by_stop)


def test_tiploc_map_joins_platform_groups_by_stanox_and_name():
    tiplocs = {"HGHI": {"stanox": "54293", "tps_description": "HIGHBURY & ISLINGTON"},
               "HIGHBYA": {"stanox": "52053", "tps_description": "HIGHBURY & ISLINGTON"},
               "HIGHBYE": {"stanox": "52051", "tps_description": "HIGHBURY AND ISLINGTON ELL"},
               "LNDNBDC": {"stanox": "87601", "tps_description": "LONDON BRIDGE"},
               "LNDNBDE": {"stanox": "87601", "tps_description": "LONDON BRIDGE"},
               "CAMBSTH": {"stanox": "47211", "tps_description": "CAMBRIDGE SOUTH"},
               "CAMHTH": {"stanox": "52738", "tps_description": "CAMBRIDGE HEATH"}}
    m = tt._tiploc_map(tiplocs, {"910GHGHI": {}, "910GLNDNBDC": {}, "910GCAMHTH": {}})
    assert m["HIGHBYA"] == m["HIGHBYE"] == "910GHGHI"
    assert m["LNDNBDE"] == "910GLNDNBDC"
    assert "CAMBSTH" not in m  # Cambridge South is not Cambridge Heath


def test_direct_and_one_change_journeys():
    a = _trip("A1", "mildmay", [("910GHGHI", "11:10"), ("910GCNNB", "11:12"), ("910GDALSKLD", "11:14"), ("910GHACKNYC", "11:17")])
    b = _trip("B1", "windrush", [("910GCNNB", "11:20"), ("910GHAKNYNM", "11:30")])
    dy = _day([a, b])
    found = tt.find_journeys(dy, {"910GHGHI": 11 * 60 + 5}, {"910GHACKNYC", "910GHAKNYNM"}, lambda t, s: True)
    routes = {tuple((dy.trips[h.trip].uid, dy.trips[h.trip].stops[h.alight]) for h in j) for j in found}
    assert (("A1", "910GHACKNYC"),) in routes
    assert (("A1", "910GCNNB"), ("B1", "910GHAKNYNM")) in routes  # 5 min change at Canonbury
    # A train the rules can never carry the bike on is not boarded.
    none = tt.find_journeys(dy, {"910GHGHI": 11 * 60 + 5}, {"910GHACKNYC"}, lambda t, s: t.line != "mildmay")
    assert not none


def test_missed_train_and_short_change_are_not_offered():
    a = _trip("A1", "mildmay", [("910GHGHI", "11:10"), ("910GCNNB", "11:12")])
    b = _trip("B1", "windrush", [("910GCNNB", "11:15"), ("910GHAKNYNM", "11:25")])  # only 3 min to change
    dy = _day([a, b])
    assert not tt.find_journeys(dy, {"910GHGHI": 11 * 60 + 11}, {"910GCNNB"}, lambda t, s: True)
    assert not tt.find_journeys(dy, {"910GHGHI": 11 * 60}, {"910GHAKNYNM"}, lambda t, s: True)


def test_a_change_that_saves_nothing_is_dropped():
    direct = _trip("D", "weaver", [("910GLIVST", "08:16"), ("910GBTHNLGR", "08:20"), ("910GWLTWCEN", "08:31")])
    first = _trip("F", "weaver", [("910GLIVST", "08:18"), ("910GBTHNLGR", "08:22")])
    second = _trip("G", "weaver", [("910GBTHNLGR", "08:34"), ("910GWLTWCEN", "08:46")])
    dy = _day([direct, first, second])
    found = tt.find_journeys(dy, {"910GLIVST": 8 * 60 + 10}, {"910GWLTWCEN"}, lambda t, s: True)
    assert [[dy.trips[h.trip].uid for h in j] for j in found] == [["D"]]


def _with_calls(l, calls):
    l.calls = [(sid, datetime.fromisoformat(f"2026-11-04T{t}").replace(tzinfo=LONDON),
                datetime.fromisoformat(f"2026-11-04T{t}").replace(tzinfo=LONDON), True) for sid, t in calls]
    return l


def test_thameslink_boarding_in_central_london_inside_the_evening_window_is_not_allowed(ev):
    # Northbound from Farringdon 18:59; the train leaves St Pancras at 19:04. Any central
    # London departure inside 16:00-19:00 counts, so this train is not allowed.
    l = _with_calls(leg("national-rail", "thameslink", ["910GFRNDNLT", "910GSTPXBOX", "910GKNTSHTN"], "18:59", "19:10"),
                    [("910GBLFR", "18:55"), ("910GFRNDNLT", "18:59"), ("910GSTPXBOX", "19:04"), ("910GKNTSHTN", "19:10")])
    assert ev.evaluate(l, BikeClass.CONVENTIONAL).decision == Decision.NOT_ALLOWED


def test_train_time_at_an_anchor_after_the_rider_alights_is_exact(ev):
    # Towards London: the rider gets off at Kentish Town 09:56 and the train reaches
    # St Pancras at 10:01, after the 07:00-10:00 window. Five minutes earlier, it is inside.
    l = _with_calls(leg("national-rail", "thameslink", ["910GMLHB", "910GHDON", "910GKNTSHTN"], "09:40", "09:56"),
                    [("910GMLHB", "09:40"), ("910GHDON", "09:44"), ("910GKNTSHTN", "09:56"), ("910GSTPXBOX", "10:01")])
    el = ev.evaluate(l, BikeClass.CONVENTIONAL)
    assert el.decision.recommendable and el.best_guess is None
    l2 = _with_calls(leg("national-rail", "thameslink", ["910GMLHB", "910GHDON", "910GKNTSHTN"], "09:30", "09:46"),
                     [("910GMLHB", "09:30"), ("910GHDON", "09:34"), ("910GKNTSHTN", "09:46"), ("910GSTPXBOX", "09:51")])
    assert ev.evaluate(l2, BikeClass.CONVENTIONAL).decision == Decision.NOT_ALLOWED


def test_a_train_found_from_a_farther_station_is_also_offered_from_the_nearer_one():
    # Rider report 2026-11-15: the 09:50 was offered from Caledonian Road (14 min away)
    # but not from Highbury & Islington (6 min), which it also calls at: the 70-minute
    # window ran out sooner there.
    early = _trip("E1", "mildmay", [("910GCLDNNRB", "09:26"), ("910GHGHI", "09:30"), ("910GHACKNYW", "09:40")])
    late = _trip("L1", "mildmay", [("910GCLDNNRB", "09:50"), ("910GHGHI", "09:54"), ("910GHACKNYW", "10:04")])
    dy = _day([early, late])
    ready = {"910GHGHI": 8 * 60 + 40, "910GCLDNNRB": 8 * 60 + 41}
    found = tt.find_journeys(dy, ready, {"910GHACKNYW"}, lambda t, s: True, window_min=70)
    boards = {(dy.trips[j[0].trip].uid, dy.trips[j[0].trip].stops[j[0].board]) for j in found}
    assert ("L1", "910GCLDNNRB") in boards and ("L1", "910GHGHI") in boards


def test_no_change_at_a_station_the_rider_reaches_as_fast():
    # Riding to Canonbury to take a train back to Highbury & Islington, which is no
    # farther away, to change there: never useful.
    back = _trip("W1", "windrush", [("910GCNNB", "09:20"), ("910GHGHI", "09:24")])
    on = _trip("M1", "mildmay", [("910GHGHI", "09:30"), ("910GHACKNYW", "09:40")])
    dy = _day([back, on])
    ready = {"910GHGHI": 9 * 60 + 5, "910GCNNB": 9 * 60 + 8}
    found = tt.find_journeys(dy, ready, {"910GHACKNYW"}, lambda t, s: True)
    assert all(len(j) == 1 for j in found) and found
