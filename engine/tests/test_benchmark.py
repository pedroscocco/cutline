"""The benchmark's own logic: dates and expectation matching."""

from datetime import date
from types import SimpleNamespace

from cutline import benchmark
from cutline.model import Candidate, Decision

from .conftest import MILDMAY, leg


def _cand(*legs):
    return Candidate("hybrid", legs[0].depart, legs[-1].arrive, list(legs), Decision.ALLOWED, [], 0, {})


def test_trip_time_skips_today_and_public_holidays():
    # 2026-12-28 is a fixture holiday (Monday); asking on the Sunday before skips it.
    t = benchmark.trip_time({"weekday": "mon", "time": "08:15"}, date(2026, 12, 27))
    assert (t.date(), t.hour, t.minute) == (date(2027, 1, 4), 8, 15)
    assert benchmark.trip_time({"weekday": "wed", "time": "11:00"}, date(2026, 11, 4)).date() == date(2026, 11, 11)


def test_expect_and_forbid():
    direct = _cand(leg("overground", "mildmay", MILDMAY, "11:10", "11:17"))
    r = SimpleNamespace(options=[direct], blocked=[])
    trip = {"expect": [{"route": [{"line": "mildmay", "board": ["910GHGHI"], "alight": "910GHACKNYC"}], "within": 1}],
            "forbid": [{"line": "windrush"}]}
    assert all(c["ok"] for c in benchmark.check(trip, r))
    bad = benchmark.check({"forbid": [{"line": "mildmay", "board": "910GHGHI"}]}, r)
    assert bad[0]["offered_at_ranks"] == [1] and not bad[0]["ok"]
    miss = benchmark.check({"expect": [{"route": [{"line": "mildmay", "alight": "910GCNNB"}]}]}, r)
    assert miss[0]["rank"] is None and not miss[0]["ok"]
