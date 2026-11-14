"""Journey planning ops: the main use case."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ..adapters import places
from ..calendar import LONDON
from ..model import BikeClass
from ..search import PREFERENCES, Planner, SearchParams, SearchResult, timetable_info
from ..serialize import facilities_for, iso, option_brief, option_json
from . import jobs
from .common import Bike, Location, Pace, Preference, When, parse_when, resolve_location
from .registry import op


def run_plan(origin: dict, destination: dict, when, preference: str = "balanced", max_cycle_min: float | None = None,
             pace: float = 1.0, bike: str = "conventional") -> SearchResult:
    """Shared planner call used by every journey op and the app endpoint."""
    planner = Planner(SearchParams(preference=preference, max_total_cycle_min=max_cycle_min,
                                   cycle_time_factor=max(0.6, min(pace, 2.0))))
    return planner.plan((origin["lat"], origin["lon"]), (destination["lat"], destination["lon"]), when, BikeClass(bike))


def app_payload(r: SearchResult, origin: dict, destination: dict, when, preference, max_cycle_min, pace, bike, fac: dict) -> dict:
    return {
        "request": {"from": origin, "to": destination, "depart_at": iso(when), "preference": preference,
                    "max_cycle_min": max_cycle_min, "pace": pace, "bike": bike},
        "options": [option_json(c, fac) for c in r.options],
        "blocked": [option_json(c, {}) for c in r.blocked],
        "earliest_legal": [option_json(c, fac) for c in r.later_legal],
        "cycle_only": option_json(r.baseline, {}) if r.baseline else None,
        "meta": _meta(r),
    }


def plan_for_app(origin: dict, destination: dict, when, preference, max_cycle_min, pace, bike) -> dict:
    """Full response shape rendered by the mobile app (/v1/plan)."""
    r = run_plan(origin, destination, when, preference, max_cycle_min, pace, bike)
    return app_payload(r, origin, destination, when, preference, max_cycle_min, pace, bike, facilities_for(r.options[:5]))


def _meta(r: SearchResult) -> dict:
    from ..eligibility import load_rules
    return {"day_type": r.stats.get("day_type"), "live": r.stats.get("live", False),
            "elapsed_s": r.stats.get("elapsed_s"), "timetable_calls": r.stats.get("timetable_calls"),
            "estimated_pairs": r.stats.get("estimated_pairs"), "timetable_errors": r.stats.get("timetable_errors", []),
            "hidden_by_cycle_cap": r.stats.get("hidden_by_cycle_cap", 0), "rule_pack": load_rules()["version"],
            "local_journeys": r.stats.get("local_journeys"), "live_trains": r.stats.get("live_trains", 0),
            "timetable": (timetable_info().get("national_rail") or {}).get("extract_timestamp"),
            "notes": ["Station facility data is informational: lifts or step-free access do not mean bikes are allowed.",
                      "Bike permission does not guarantee space on the train."]}


def _resolved(o: dict) -> dict:
    return {k: o[k] for k in ("label", "lat", "lon", "resolved_by") if k in o} | (
        {"alternatives": o["alternatives"]} if o.get("alternatives") else {})


@op("journeys", title="Plan bike + train journeys", primary=True)
def plan_journeys(
    origin: Location,
    destination: Location,
    depart_at: When = None,
    preference: Preference = "balanced",
    max_cycle_min: Annotated[float | None, Field(ge=0, description="Hide options with more total cycling than this (minutes).")] = None,
    pace: Pace = 1.0,
    bike: Bike = "conventional",
    limit: Annotated[int, Field(ge=1, le=10, description="Maximum ranked options to return.")] = 5,
    include_legs: Annotated[bool, Field(description="Include structured legs (times, stations, bike rule + sources).")] = False,
    include_geometry: Annotated[bool, Field(description="Include map polylines in legs (large).")] = False,
) -> dict:
    """Ranked door-to-door options for cycling with your own bike plus trains it may legally ride.

    Returns options ranked by `preference` (cycling all the way is always one of
    them), each with a one-line summary, plain-English steps, total cycling,
    bike-rule status and warnings. Options a bike is definitely not allowed on
    are never ranked; they are listed under `not_possible` with the reason,
    together with the earliest legal train if a peak window blocks the route.
    Status values: allowed, not_guaranteed (allowed, space at staff discretion),
    uncertain (probably allowed; a train time was estimated), unchecked (no rule
    coverage for that operator). Times are London local.
    """
    o, d = resolve_location(origin), resolve_location(destination)
    when = parse_when(depart_at)
    r = run_plan(o, d, when, preference, max_cycle_min, pace, bike)
    fac = facilities_for(r.options[:limit]) if include_legs else {}
    return {
        "from": _resolved(o), "to": _resolved(d), "depart_at": iso(when), "preference": preference,
        "options": [option_brief(c, i + 1, fac, include_legs, include_geometry, (o["label"], d["label"]))
                    for i, c in enumerate(r.options[:limit])],
        "not_possible": [option_brief(c, labels=(o["label"], d["label"])) for c in r.blocked[:3]],
        "earliest_legal_if_blocked": [option_brief(c, labels=(o["label"], d["label"])) for c in r.later_legal],
        "meta": _meta(r),
    }


@op("journeys", title="Best journey for a preference", primary=True)
def best_journey(
    origin: Location,
    destination: Location,
    depart_at: When = None,
    preference: Preference = "least_cycling",
    max_cycle_min: Annotated[float | None, Field(ge=0, description="Maximum total cycling minutes.")] = None,
    pace: Pace = 1.0,
    bike: Bike = "conventional",
) -> dict:
    """The single top option for the given preference, with step-by-step legs and sources.

    Use this when you just need an answer ("get me there with the least
    cycling"). Defaults to least_cycling because riders usually ask Cutline
    when they do not want to cycle the whole way.
    """
    o, d = resolve_location(origin), resolve_location(destination)
    when = parse_when(depart_at)
    r = run_plan(o, d, when, preference, max_cycle_min, pace, bike)
    if not r.options:
        return {"from": _resolved(o), "to": _resolved(d), "best": None,
                "reason": "No option within the cycling limit.", "meta": _meta(r)}
    fac = facilities_for(r.options[:1])
    lab = (o["label"], d["label"])
    best = option_brief(r.options[0], 1, fac, include_legs=True, labels=lab)
    runner_up = option_brief(r.options[1], 2, labels=lab) if len(r.options) > 1 else None
    return {"from": _resolved(o), "to": _resolved(d), "depart_at": iso(when), "preference": preference,
            "best": best, "runner_up": runner_up,
            "cycle_only": option_brief(r.baseline) if r.baseline and r.options[0].kind != "cycle_only" else None,
            "meta": _meta(r)}


@op("journeys", title="Compare preferences")
def compare_preferences(
    origin: Location,
    destination: Location,
    depart_at: When = None,
    pace: Pace = 1.0,
    bike: Bike = "conventional",
) -> dict:
    """Top option under every preference, so an agent or rider can see the trade-off at a glance.

    Runs one search and re-ranks it four ways (the station and timetable
    lookups are shared through the cache).
    """
    o, d = resolve_location(origin), resolve_location(destination)
    when = parse_when(depart_at)
    out = {}
    for pref in PREFERENCES:
        r = run_plan(o, d, when, pref, None, pace, bike)
        out[pref] = option_brief(r.options[0], 1) if r.options else None
    return {"from": _resolved(o), "to": _resolved(d), "depart_at": iso(when), "top_by_preference": out}


@op("journeys", title="Start a live plan")
def start_journey_plan(
    origin: Location,
    destination: Location,
    depart_at: When = None,
    preference: Preference = "balanced",
    max_cycle_min: Annotated[float | None, Field(ge=0, description="Hide options with more total cycling (minutes).")] = None,
    pace: Pace = 1.0,
    bike: Bike = "conventional",
) -> dict:
    """Start planning and return at once with the cycle-only option; poll journey_plan_progress for trains as they arrive."""
    o, d = resolve_location(origin), resolve_location(destination)
    job = jobs.start(o, d, parse_when(depart_at), preference, max_cycle_min, pace, bike)
    return jobs.brief(job)


@op("journeys", title="Live plan progress")
def journey_plan_progress(job_id: Annotated[str, Field(description="job_id from start_journey_plan.")]) -> dict:
    """Options found so far, and which station pairs are still being checked. `done` is true when finished."""
    job = jobs.get(job_id)
    if not job:
        return {"error": f"unknown or expired job {job_id}"}
    return jobs.brief(job)


@op("places", title="Search places", primary=True)
def search_places(
    query: Annotated[str, Field(min_length=2, description="Place, business, building, street, station or postcode in Greater London.")],
    limit: Annotated[int, Field(ge=1, le=12)] = 6,
    session: Annotated[str | None, Field(description="Optional autocomplete session token; reuse it for the keystrokes of one search.")] = None,
) -> dict:
    """Find places in Greater London. A result with a place_id and no coordinates is resolved with resolve_place."""
    r = places.search(query, limit, session)
    return {"query": query, "provider": r["provider"], "attribution": r.get("attribution"),
            "results": [h | ({"latlon": f"{h['lat']:.5f},{h['lon']:.5f}"} if h.get("lat") is not None else {}) for h in r["results"]]}


@op("places", title="Resolve a place")
def resolve_place(
    place_id: Annotated[str, Field(description="place_id from search_places.")],
    session: Annotated[str | None, Field(description="The session token used for the search.")] = None,
) -> dict:
    """Coordinates and full address for a search result that has a place_id."""
    d = places.google_details(place_id, session)
    return d or {"error": "place not found"}
