"""Search-level invariants with fake adapters (offline, deterministic)."""

from datetime import datetime, timedelta

import pytest

from cutline import search
from cutline.calendar import LONDON
from cutline.model import BikeClass, CycleLeg, Decision, Provenance, TransitLeg
from cutline.search import PREFERENCES, Planner, SearchParams, status_of

from .conftest import MILDMAY, leg, stop  # noqa: F401


O, D = (51.5560, -0.1176), (51.5450, -0.0553)
T0 = datetime(2026, 11, 4, 11, 0, tzinfo=LONDON)


def _cyc(a, b, fn, tn, minutes):
    return CycleLeg(fn, tn, minutes * 250, minutes * 60, [a, b], Provenance("fake-cycle", "2026-11-02"))


@pytest.fixture
def fake(monkeypatch):
    state = {"journeys": None}

    def cycle(a, b, fn, tn):
        return _cyc(a, b, fn, tn, 30 if (fn, tn) == ("Start", "Destination") else 5)

    def cycle_many(origin, targets, origin_name, reverse=False):
        return [_cyc(origin, xy, origin_name, n, 5) for xy, n in targets]

    def stations_near(lat, lon, r):
        sid = "910GHGHI" if (lat, lon) == O else "910GHACKNYC"
        return [{"stop": stop(sid), "modes": ["overground"], "lines": ["mildmay"], "crow_m": 100}]

    def rail_journeys(a, b, t, max_changes=1):
        return state["journeys"](t) if state["journeys"] else []

    monkeypatch.setattr(search.gh, "cycle", cycle)
    monkeypatch.setattr(search.gh, "cycle_many", cycle_many)
    monkeypatch.setattr(search.gh, "engine_info", lambda: {"version": "fake", "osm_data_date": "2026-11-01"})
    monkeypatch.setattr(search.tfl, "stations_near", stations_near)
    monkeypatch.setattr(search.tfl, "rail_journeys", rail_journeys)
    monkeypatch.setattr(search.timetable, "day", lambda d: None)  # TfL path; the local timetable has its own tests
    monkeypatch.setattr(search.tfl, "planned_status", lambda *a, **k: state.get("planned", {}))
    monkeypatch.setattr(search.tfl, "arrivals", lambda sid: (state.get("arrivals", []), {"retrieved_at": "now"}))
    monkeypatch.setattr(search.darwin, "available", lambda: False)  # Darwin has its own tests
    return state


def _j(l: TransitLeg):
    return {"depart": l.depart, "arrive": l.arrive, "legs": [l], "meta": {}}


def test_hybrid_found_and_explained(fake):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:10", "11:17"))]
    r = Planner().plan(O, D, T0)
    assert r.hybrids and r.hybrids[0].decision == Decision.ALLOWED
    assert r.recommendation.kind == "hybrid"
    traces = [t for l in r.hybrids[0].legs if hasattr(l, "trace") for t in l.trace]
    assert any(t.source_url and "tfl.gov.uk" in t.source_url for t in traces)


def test_forbidden_leg_never_recommended(fake):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:10", "11:17"))]
    r = Planner().plan(O, D, T0, BikeClass.EBIKE)
    # No rule permits a non-folding e-bike on any line here, so candidate
    # generation never even queries the timetable.
    assert not r.hybrids and not r.stats["origin_stations"]
    assert r.recommendation.kind == "cycle_only"


def test_forbidden_leg_rejected_with_reason(fake):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "08:30", "08:37"))]
    r = Planner().plan(O, D, T0.replace(hour=8, minute=15))
    assert not r.hybrids and r.rejected[0].decision == Decision.NOT_ALLOWED
    assert "07:30-09:30" in r.rejected[0].rejected_reasons[0]


def test_unknown_leg_shown_with_warning_below_confirmed(fake):
    fake["journeys"] = lambda t: [_j(leg("national-rail", "southeastern", ["910GHGHI", "910GHACKNYC"], "11:10", "11:17"))]
    r = Planner().plan(O, D, T0)
    h = r.hybrids[0]
    assert h.decision == Decision.UNKNOWN and status_of(h) == "unchecked"
    assert any("not checked" in w for w in h.warnings)
    assert r.options[0].kind == "cycle_only"  # confirmed options always rank first


def test_definitely_forbidden_never_in_options(fake):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "08:30", "08:37"))]
    for pref in PREFERENCES:
        r = Planner(SearchParams(preference=pref)).plan(O, D, T0.replace(hour=8, minute=15))
        assert all(c.decision != Decision.NOT_ALLOWED for c in r.options)


def test_least_cycling_prefers_hybrid_even_when_slower(fake):
    # Hybrid arrives later than cycling (30 min) but cycles only 10 min.
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:20", "11:45"))]
    fast = Planner(SearchParams(preference="fastest")).plan(O, D, T0)
    lazy = Planner(SearchParams(preference="least_cycling")).plan(O, D, T0)
    assert fast.options[0].kind == "cycle_only"
    assert lazy.options[0].kind == "hybrid" and lazy.options[0].cycle_min == pytest.approx(10)


def test_cycle_cap_hides_long_rides(fake):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:20", "11:45"))]
    r = Planner(SearchParams(max_total_cycle_min=15)).plan(O, D, T0)
    assert all(c.cycle_min <= 15 for c in r.options) and r.options


def test_estimated_timetable_when_source_cannot_answer(fake, monkeypatch):
    target = datetime(2027, 3, 3, 11, 0, tzinfo=LONDON)  # far ahead: source "fails"
    def journeys(t):
        if t.date() == target.date():
            return None
        return [_j(leg("overground", "mildmay", MILDMAY, "11:10", "11:17", day=t.date().isoformat()))]
    fake["journeys"] = journeys
    r = Planner().plan(O, D, target)
    h = r.hybrids[0]
    assert h.confidence == "estimated" and any("estimated" in w for w in h.warnings)
    t = next(l for l in h.legs if isinstance(l, TransitLeg))
    assert t.depart.date() == target.date() and t.estimated


def test_timetable_outage_does_not_invent_service(fake):
    fake["journeys"] = lambda t: None  # adapter error (e.g. planner horizon)
    r = Planner().plan(O, D, T0)
    assert not r.hybrids and r.recommendation.kind == "cycle_only"
    assert r.stats["timetable_errors"]


def test_missed_train_is_not_offered(fake):
    # Ready at 11:08 (5 min ride + 3 min entry); an 11:06 train cannot be caught.
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:06", "11:13"))]
    r = Planner().plan(O, D, T0)
    assert not r.hybrids


def test_peak_block_offers_earliest_legal_alternative(fake):
    def journeys(t):
        t = t.astimezone(LONDON)
        if t.hour < 9 or (t.hour == 9 and t.minute < 30):
            return [_j(leg("overground", "mildmay", MILDMAY, "08:30", "08:37"))]
        return [_j(leg("overground", "mildmay", MILDMAY, "09:31", "09:38"))]
    fake["journeys"] = journeys
    r = Planner().plan(O, D, T0.replace(hour=8, minute=15))
    assert not r.hybrids and r.rejected
    assert r.later_legal and r.later_legal[0].legs[3].depart.strftime("%H:%M") == "09:31"


def test_pace_factor_scales_all_cycle_legs(fake):
    fake["journeys"] = lambda t: []
    slow = Planner(SearchParams(cycle_time_factor=1.2)).plan(O, D, T0)
    assert slow.baseline.duration_min == pytest.approx(36)


def test_incremental_run_matches_plan_and_shows_cycle_first(fake):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:20", "11:45"))]
    p = Planner()
    run = p.prepare(O, D, T0)
    first = p.snapshot(run)
    assert [c.kind for c in first.options] == ["cycle_only"]  # available before any train answers
    for pair in run.chosen:
        js, est = p.fetch_pair(run, pair)
        p.ingest(run, pair, js, est)
    p.finish(run)
    assert any(c.kind == "hybrid" for c in p.snapshot(run, final=True).options)
    assert len(p.snapshot(run).options) == len(Planner().plan(O, D, T0).options)  # repeat snapshots are stable


def test_failing_pair_does_not_sink_the_plan(fake, monkeypatch):
    def boom(t):
        raise RuntimeError("tfl down")
    fake["journeys"] = boom
    p = Planner()
    run = p.prepare(O, D, T0)
    js, est = p.fetch_pair(run, run.chosen[0])
    assert js is None


@pytest.mark.parametrize("near_first", [True, False])
def test_same_train_from_two_pairs_keeps_the_better_one_in_any_order(fake, near_first):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:20", "11:45"))]
    p = Planner()
    run = p.prepare(O, D, T0)
    pair = run.chosen[0]
    far = list(pair)
    far[5] = _cyc(pair[4]["stop"], D, "Station", "Destination", 9)  # same train, longer last ride
    pairs = [pair, tuple(far)] if near_first else [tuple(far), pair]
    for x in pairs:
        js, est = p.fetch_pair(run, x)
        p.ingest(run, x, js, est)
    hybrids = [c for c in run.options if c.kind == "hybrid"]
    assert len(hybrids) == 1
    assert hybrids[0].cycle_min == pytest.approx(10)


def test_shown_span_total_matches_the_clock_times():
    leave = datetime(2026, 11, 6, 10, 13, 40, tzinfo=LONDON)
    arrive = datetime(2026, 11, 6, 11, 5, 20, tzinfo=LONDON)
    shown_leave, shown_arrive, total = search.shown_span(leave, arrive)
    assert (shown_leave.strftime("%H:%M"), shown_arrive.strftime("%H:%M")) == ("10:13", "11:06")
    assert total == 53
    on_the_minute = datetime(2026, 11, 6, 11, 5, tzinfo=LONDON)
    assert search.shown_span(on_the_minute, on_the_minute)[1:] == (on_the_minute, 0)


def test_shown_span_ride_total_is_the_ride_time():
    leave = datetime(2026, 11, 6, 10, 28, 50, tzinfo=LONDON)
    shown_leave, shown_arrive, total = search.shown_span(leave, leave + timedelta(minutes=64.4), ride_only=True)
    assert total == 64
    assert shown_arrive - shown_leave == timedelta(minutes=64)


def test_a_direct_train_is_asked_about_even_when_closer_stations_fill_the_budget(fake, monkeypatch):
    # Stepney Green -> Holloway, 12 Nov: near Tube and Great Northern stations used every
    # timetable call, so the one-train Windrush pair from Whitechapel was never asked.
    from cutline.model import Stop

    near = [{"stop": Stop(f"940GNEAR{i}", f"Near {i}", O[0] + i * 1e-4, O[1]), "modes": ["tube"],
             "lines": {"district"}, "crow_m": 100} for i in range(12)]
    far = {"stop": stop("910GHGHI"), "modes": ["overground"], "lines": {"mildmay"}, "crow_m": 3000}
    ends = [{"stop": Stop(f"910GEND{i}", f"End {i}", D[0] + i * 1e-4, D[1]), "modes": ["national-rail"],
             "lines": {"great-northern"}, "crow_m": 100} for i in range(3)]
    dest = {"stop": stop("910GHACKNYC"), "modes": ["overground"], "lines": {"mildmay"}, "crow_m": 2000}

    def cycle_many(origin, targets, origin_name, reverse=False):
        # The direct pair needs the most cycling, so neither old ranking reached it.
        return [_cyc(origin, xy, origin_name, n, 12 if n in ("Highbury & Islington", far["stop"].name,
                                                             dest["stop"].name) else 3) for xy, n in targets]

    monkeypatch.setattr(search.gh, "cycle_many", cycle_many)
    monkeypatch.setattr(search.tfl, "stations_near", lambda lat, lon, r: near + [far] if (lat, lon) == O else ends + [dest])
    run = Planner().prepare(O, D, T0)
    asked = {(fo["stop"].id, fd["stop"].id) for _, _, fo, _, fd, _ in run.chosen}
    assert ("910GHGHI", "910GHACKNYC") in asked


def test_planned_part_closure_drops_a_leg_inside_it_and_warns_otherwise(fake):
    from cutline.search import _closes
    l = leg("overground", "mildmay", MILDMAY, "11:10", "11:17")
    st = lambda r: {"severity": 5, "status": "Part Closure", "reason": r}
    assert _closes(st("MILDMAY: Saturday, no service between Canonbury and Hackney Central."), l)
    assert _closes(st("No service between Dalston Kingsland and Stratford."), l)  # passes a boundary
    assert not _closes(st("No service between Hackney Central and Stratford."), l)  # the leg ends at the boundary
    assert not _closes(st("No service between Willesden Junction and Richmond."), l)
    assert _closes({"severity": 4, "status": "Planned Closure", "reason": "Line closed."}, l)
    assert not _closes({"severity": 0, "status": "Special Service", "reason": "Strike between A and B"}, l)


def test_a_planned_closure_moves_an_option_to_not_possible(fake):
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, "11:10", "11:17", day="2027-02-03"))]
    fake["planned"] = {"mildmay": [{"severity": 4, "status": "Planned Closure", "reason": "No Mildmay line service.",
                                    "periods": []}]}
    r = Planner().plan(O, D, datetime(2027, 2, 3, 11, 0, tzinfo=LONDON))
    assert not r.hybrids and r.blocked and "Planned Closure" in r.blocked[0].rejected_reasons[-1]


def test_live_prediction_matches_the_train_and_flags_a_delay(fake):
    from cutline.search import _match_prediction
    l = leg("overground", "mildmay", MILDMAY, "11:10", "11:17")
    l.calls = [(s.id, l.depart, l.depart, True) for s in l.stops]
    utc = lambda hm: f"2026-11-04T{hm}:00Z"  # November: London is on UTC
    preds = [{"lineId": "mildmay", "destinationNaptanId": "910GRICHMND", "expectedArrival": utc("11:11")},  # wrong way
             {"lineId": "windrush", "destinationNaptanId": "910GHACKNYC", "expectedArrival": utc("11:10")},
             {"lineId": "mildmay", "destinationNaptanId": "910GHACKNYC", "expectedArrival": utc("11:14")},
             {"lineId": "mildmay", "destinationNaptanId": "910GHACKNYC", "expectedArrival": utc("11:40")}]
    assert _match_prediction(l, preds)["expectedArrival"] == utc("11:14")


def test_a_missing_prediction_warns_only_when_the_feed_skips_the_train(fake):
    from cutline.search import _skipped_by_feed
    l = leg("overground", "mildmay", MILDMAY, "11:10", "11:17")
    l.calls = [(s.id, l.depart, l.depart, True) for s in l.stops]
    utc = lambda hm: f"2026-11-04T{hm}:00Z"
    # Only an earlier train is predicted: the feed may not reach this far, so no warning.
    assert not _skipped_by_feed(l, [{"lineId": "mildmay", "destinationNaptanId": "910GHACKNYC", "expectedArrival": utc("10:55")}])
    # A later train the same way is predicted but this one is not: it may not run.
    assert _skipped_by_feed(l, [{"lineId": "mildmay", "destinationNaptanId": "910GHACKNYC", "expectedArrival": utc("11:25")}])
    # A later train the other way says nothing about this one.
    assert not _skipped_by_feed(l, [{"lineId": "mildmay", "destinationNaptanId": "910GRICHMND", "expectedArrival": utc("11:25")}])


def _darwin_leg():
    l = leg("overground", "mildmay", MILDMAY, "11:10", "11:17")
    l.provenance = Provenance("fixture", "2026-11-02", {"operator": "LO"})
    return l


def _svc(std, etd="On time", **k):
    return {"std": std, "etd": etd, "platform": "7", "operatorCode": "LO", "serviceID": "x",
            "destination": [{"locationName": "Stratford (London)"}]} | k


def test_darwin_matches_by_scheduled_time_and_reads_the_estimate():
    from cutline.search import _darwin_live
    l = _darwin_leg()
    on = _darwin_live(l, [_svc("11:02"), _svc("11:10")], {"retrieved_at": "now"})
    assert on["late_min"] == 0 and on["platform"] == "7" and on["source"] == "National Rail (Darwin)"
    late = _darwin_live(l, [_svc("11:10", "11:16", delayReason="a signalling fault")], {})
    assert late["late_min"] == 6 and "T11:16" in late["expected"] and "signalling" in late["reason"]
    assert _darwin_live(l, [_svc("11:10", "Delayed")], {})["late_min"] is None


def test_darwin_cancellation_and_a_missing_train():
    from cutline.search import _darwin_live
    l = _darwin_leg()
    assert _darwin_live(l, [_svc("11:10", "Cancelled", isCancelled=True, cancelReason="a broken down train")], {})["cancelled"]
    assert _darwin_live(l, [_svc("11:10", filterLocationCancelled=True)], {})["cancelled"]  # won't stop where you get off
    assert _darwin_live(l, [_svc("11:15")], {})["missing"]  # the operator's next train is listed, this one is not
    assert _darwin_live(l, [_svc("11:15", operatorCode="GN")], {}) is None  # says nothing about this train


def test_a_cancelled_train_moves_the_option_to_not_possible(fake, monkeypatch):
    from cutline import search
    start = datetime.now(LONDON).replace(second=0, microsecond=0)
    now = start + timedelta(minutes=25)  # the train
    hm = lambda d: d.strftime("%H:%M")
    fake["journeys"] = lambda t: [_j(leg("overground", "mildmay", MILDMAY, hm(now), hm(now + timedelta(minutes=7)),
                                         day=now.date().isoformat()))]
    monkeypatch.setattr(search.darwin, "available", lambda: True)
    monkeypatch.setattr(search.timetable, "crs_of", lambda sid: "XXX")
    monkeypatch.setattr(search.darwin, "departures", lambda *a, **k: (
        [_svc(hm(now), "Cancelled", isCancelled=True, cancelReason="This train has been cancelled because of a fault")],
        {"retrieved_at": "now"}))
    r = Planner().plan(O, D, start)
    assert not r.hybrids and r.blocked and "cancelled" in r.blocked[0].rejected_reasons[-1]
