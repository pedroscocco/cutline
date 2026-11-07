"""Eligibility fixtures derived from the 17-case London validation suite
(docs/research/prior-art-standards-validation.md) plus spike-specific cases.

Required properties (docs/feasibility-report.md, "Phase 3 constraints"):
every prohibited fixture is rejected, every recommended leg has non-unknown
provenance, time/direction boundaries flip correctly and ambiguous joins are
withheld.
"""

import pytest

from cutline.model import BikeClass, Decision

from .conftest import leg

A, NBG, U, NO = (Decision.ALLOWED, Decision.ALLOWED_BUT_NOT_GUARANTEED, Decision.UNKNOWN, Decision.NOT_ALLOWED)
WEAVER = ["910GWLTWCEN", "910GSTJMSST", "910GCLAPTON", "910GHAKNYNM", "910GBTHNLGR", "910GLIVST"]
MILDMAY = ["910GHGHI", "910GCNNB", "910GDALSKLD", "910GHACKNYC"]


def check(ev, l, expected, bike=BikeClass.CONVENTIONAL):
    e = ev.evaluate(l, bike)
    assert e.decision == expected, f"{e.decision}: {e.summary}\n" + "\n".join(map(str, e.trace))
    if e.decision.recommendable:  # provenance is mandatory for anything we would recommend
        assert any(t.source_url for t in e.trace)
    return e


# LO-AM-IN / LO-AM-OUT / LO-PM-PAIR -------------------------------------------
def test_lo_am_inbound_rejected(ev):
    check(ev, leg("overground", "weaver", WEAVER, "08:00", "08:15"), NO)


def test_lo_am_outbound_counter_peak_allowed_and_cited(ev):
    e = check(ev, leg("overground", "weaver", WEAVER[::-1], "08:16", "08:31"), A)
    assert any(t.rule_id == "tfl-overground-am-peak" and t.result == "overridden" for t in e.trace)
    assert "exception" in e.summary


def test_lo_pm_pair_flips(ev):
    check(ev, leg("overground", "weaver", WEAVER, "17:00", "17:15"), A)       # arriving Liverpool St 16-19
    check(ev, leg("overground", "weaver", WEAVER[::-1], "17:00", "17:15"), NO)  # leaving Liverpool St 16-19


def test_counter_peak_exception_without_anchor_time_is_withheld(ev):
    # Boarding mid-branch: the train's Liverpool Street departure time is not
    # in the source, so the exception cannot be confirmed -> UNKNOWN, not allowed.
    check(ev, leg("overground", "weaver", ["910GHAKNYNM", "910GCLAPTON", "910GSTJMSST"], "08:20", "08:27"), U)


# EL-PAD-PAIR -----------------------------------------------------------------
def test_elizabeth_paddington_direction(ev):
    check(ev, leg("elizabeth-line", "elizabeth", ["910GEALINGB", "910GACTONML", "910GPADTLL"], "08:20", "08:35"), NO)
    check(ev, leg("elizabeth-line", "elizabeth", ["910GPADTLL", "910GACTONML", "910GEALINGB"], "08:20", "08:35"), A)


def test_elizabeth_core_both_peaks(ev):
    core = ["910GPADTLL", "910GLIVSTLL"]
    check(ev, leg("elizabeth-line", "elizabeth", core, "17:00", "17:12"), NO)
    check(ev, leg("elizabeth-line", "elizabeth", core, "11:00", "11:12"), A)


# BOUNDARY ----------------------------------------------------------------------
@pytest.mark.parametrize("dep,arr,expected", [
    ("09:20:00", "09:29:59", NO),  # still on the train inside 07:30-09:30
    ("09:29:59", "09:40:00", NO),
    ("09:30:00", "09:40:00", A),
    ("15:50:00", "15:59:59", A),
    ("15:50:00", "16:00:00", NO),
    ("18:59:59", "19:10:00", NO),
    ("19:00:00", "19:10:00", A),
    ("07:20:00", "07:29:59", A),
])
def test_boundaries_flip_exactly(ev, dep, arr, expected):
    check(ev, leg("overground", "mildmay", MILDMAY, dep, arr), expected)


# HOLIDAY / weekend -------------------------------------------------------------
def test_public_holiday_lifts_peak(ev):
    check(ev, leg("overground", "mildmay", MILDMAY, "08:30", "08:37", day="2026-08-31"), A)


def test_weekend_lifts_peak(ev):
    check(ev, leg("overground", "mildmay", MILDMAY, "08:30", "08:37", day="2026-11-07"), A)


# DLR-BANK ----------------------------------------------------------------------
def test_dlr_bank_absolute_ban(ev):
    check(ev, leg("dlr", "dlr", ["940GZZDLGRE", "940GZZDLCUT", "940GZZDLSHA", "940GZZDLBNK"], "11:00", "11:20"), NO)
    check(ev, leg("dlr", "dlr", ["940GZZDLGRE", "940GZZDLCUT", "940GZZDLSHA", "940GZZDLTWG"], "11:00", "11:20"), A)


# JUBILEE-SECTION ---------------------------------------------------------------
def test_jubilee_section(ev):
    check(ev, leg("tube", "jubilee", ["940GZZLUSTD", "940GZZLUWHM", "940GZZLUCGT"], "11:00", "11:06"), A)
    # Canning Town -> Westminster leaves the permitted section: never recommended.
    e = ev.evaluate(leg("tube", "jubilee", ["940GZZLUCGT", "940GZZLUNGW", "940GZZLUWSM"], "11:00", "11:15"))
    assert not e.decision.recommendable


def test_jubilee_north_section_and_untranscribed_lines(ev):
    check(ev, leg("tube", "jubilee", ["940GZZLUFYR", "940GZZLUWHP", "940GZZLUKBN"], "11:00", "11:04"), A)
    check(ev, leg("tube", "northern", ["940GZZLUBST", "940GZZLUWSM"], "11:00", "11:10"), NO)  # outside listed sections


def test_unlisted_tube_line_banned(ev):
    check(ev, leg("tube", "victoria", ["940GZZLUBST", "940GZZLUWSM"], "11:00", "11:10"), NO)


# EL-TUBE-XFER ------------------------------------------------------------------
def test_elizabeth_to_bakerloo_interchange_rejected(ev):
    el = leg("elizabeth-line", "elizabeth", ["910GEALINGB", "910GACTONML", "910GPADTLL"], "11:00", "11:12")
    bak = leg("tube", "bakerloo", ["940GZZLUPAC", "940GZZLUWKA"], "11:18", "11:20")
    check(ev, el, A)
    ic = ev.evaluate_interchange(el, bak, BikeClass.CONVENTIONAL)
    assert ic is not None and ic.decision == NO


# TL-AM / TL-EXCEPTION / CROWDING -------------------------------------------------
def test_thameslink_am_direction(ev):
    check(ev, leg("national-rail", "thameslink", ["910GSTALBCY", "910GMLHB", "910GKNTSHTN", "910GSTPXBOX", "910GFRNDNLT"], "08:05", "08:30"), NO)
    e = check(ev, leg("national-rail", "thameslink", ["910GFRNDNLT", "910GSTPXBOX", "910GKNTSHTN", "910GMLHB", "910GSTALBCY"], "08:30", "08:55"), NBG)
    assert "staff discretion" in e.summary  # CROWDING: permission is not capacity


def test_thameslink_through_central_in_peak_rejected(ev):
    check(ev, leg("national-rail", "thameslink", ["910GKNTSHTN", "910GSTPXBOX", "910GFRNDNLT", "910GCTMSLNK", "910GBLFR", "910GHERNEH"], "08:37", "09:04"), NO)


def test_thameslink_bedford_luton_exception(ev):
    e = check(ev, leg("national-rail", "thameslink", ["910GBEDFDM", "910GFLITWCK", "910GLUTOAPY"], "08:00", "08:20"), NBG)
    assert any(t.rule_id == "thameslink-bedford-luton-exception" and t.result == "applies" for t in e.trace)


def test_thameslink_pm_outbound_anchor_unknown_is_withheld(ev):
    # Rider boards at Kentish Town at 17:53 heading north; the train passed
    # central London at an unknown time before 17:53 -> cannot confirm.
    check(ev, leg("national-rail", "thameslink", ["910GKNTSHTN", "910GHDON", "910GMLHB"], "17:53", "18:05"), U)


def test_thameslink_off_peak_outbound_allowed(ev):
    check(ev, leg("national-rail", "thameslink", ["910GKNTSHTN", "910GHDON", "910GMLHB"], "11:00", "11:12"), NBG)


# Great Northern ----------------------------------------------------------------
def test_great_northern_deep_section_ban_any_time(ev):
    check(ev, leg("national-rail", "great-northern", ["910GHGHI", "910GESSEXRD", "910GOLDST", "910GMRGT"], "11:00", "11:08", day="2026-11-07"), NO)
    check(ev, leg("national-rail", "great-northern", ["910GDRYP", "910GHGHI"], "11:00", "11:03"), NO)


def test_great_northern_outer_off_peak_allowed(ev):
    check(ev, leg("national-rail", "great-northern", ["910GFNPK", "910GHRGY"], "11:00", "11:04"), NBG)


# GWR-RES / CROSS-OP / REPLACEMENT: closed world ----------------------------------
def test_uncovered_operator_is_unknown(ev):
    check(ev, leg("national-rail", "great-western-railway", ["910GRDNGSTN", "910GPADTON"], "11:00", "11:25"), U)
    check(ev, leg("national-rail", "southeastern", ["910GBLKHTH", "910GLEWISHM"], "11:00", "11:04"), U)


def test_replacement_bus_is_never_recommended(ev):
    e = ev.evaluate(leg("replacement-bus", "thameslink", ["910GKNTSHTN", "910GMLHB"], "11:00", "11:30"))
    assert not e.decision.recommendable


# BIKE-CLASS --------------------------------------------------------------------
def test_ebike_rejected_conventional_unchanged(ev):
    l = leg("overground", "mildmay", MILDMAY, "11:00", "11:07")
    check(ev, l, A)
    check(ev, l, NO, BikeClass.EBIKE)
    check(ev, leg("national-rail", "thameslink", ["910GKNTSHTN", "910GMLHB"], "11:00", "11:12"), U, BikeClass.EBIKE)


# Best-effort estimates -----------------------------------------------------------
def test_unknown_anchor_gets_best_guess(ev):
    # Kentish Town 17:53 northbound: the train left St Pancras ~4 min earlier,
    # inside 16:00-19:00 -> strict UNKNOWN, best guess NOT_ALLOWED.
    e = check(ev, leg("national-rail", "thameslink", ["910GKNTSHTN", "910GHDON", "910GMLHB"], "17:53", "18:05"), U)
    assert e.best_guess == NO
    # 16:03 departure: train left St Pancras ~15:59, just before the window -> likely allowed.
    e = check(ev, leg("national-rail", "thameslink", ["910GKNTSHTN", "910GHDON", "910GMLHB"], "16:03", "16:15"), U)
    assert e.best_guess == NBG


def test_weaver_mid_branch_best_guess(ev):
    # Hackney Downs 08:20 northbound: Liverpool Street departure ~08:15 -> exception likely applies.
    e = check(ev, leg("overground", "weaver", ["910GHAKNYNM", "910GCLAPTON", "910GSTJMSST"], "08:20", "08:27"), U)
    assert e.best_guess == A


def test_definite_ban_has_no_best_guess(ev):
    e = check(ev, leg("overground", "mildmay", MILDMAY, "08:30", "08:37"), NO)
    assert e.best_guess is None
