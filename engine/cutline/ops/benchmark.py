"""Routing benchmark ops: run it, and record a trip a rider says was planned badly."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from .. import benchmark
from .registry import op


@op("system", title="Run the routing benchmark")
def run_benchmark(
    only: Annotated[list[str] | None, Field(description="Trip ids to run; all when omitted.")] = None,
    after: Annotated[str | None, Field(description="Plan each trip on the first matching weekday after this date (YYYY-MM-DD); default today.")] = None,
) -> dict:
    """Plan every benchmark trip and report, per trip, whether the expected routes were offered and at what rank.

    Trips come from rider reports ("Citymapper showed X, Cutline didn't"). Each names a
    weekday and time, and runs on the next such day."""
    res = benchmark.run(only, date.fromisoformat(after) if after else None)
    return res | {"report": benchmark.render(res)}


@op("system", title="Add a benchmark trip", tags=["write"])
def add_benchmark_trip(
    id: Annotated[str, Field(pattern=r"^[a-z0-9-]{3,60}$", description="Short unique id, e.g. 'stepney-home'.")],
    origin: Annotated[str, Field(description="Place key in trips.json, or a new key defined in `places`.")],
    destination: Annotated[str, Field(description="Place key, as for origin.")],
    weekday: Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
    time: Annotated[str, Field(pattern=r"^\d\d:\d\d$", description="Departure time, London local.")],
    source: Annotated[str, Field(min_length=3, description="Who reported it and what they saw elsewhere.")],
    expect: Annotated[list[dict], Field(description="Routes that should be offered: [{'route': [{'line': 'windrush', 'board': '910GWCHAPEL', 'alight': '910GHGHI'}], 'within': 3}].")] = [],
    forbid: Annotated[list[dict], Field(description="Legs that must never be offered: [{'line': 'mildmay'}].")] = [],
    preference: Literal["balanced", "least_cycling", "fastest", "fewest_changes"] = "balanced",
    places: Annotated[dict | None, Field(description="New places: {'key': {'label': '...', 'at': [lat, lon]}}.")] = None,
    seen: Annotated[str | None, Field(description="Date the rider made the trip (YYYY-MM-DD).")] = None,
) -> dict:
    """Record a trip a rider says Cutline planned badly, with the route they expected, so every engine change is measured against it."""
    trip = {"id": id, "from": origin, "to": destination, "weekday": weekday, "time": time,
            "preference": preference, "source": source}
    if seen:
        trip["seen"] = seen
    if expect:
        trip["expect"] = expect
    if forbid:
        trip["forbid"] = forbid
    if not expect and not forbid:
        raise ValueError("give at least one expect or forbid")
    return {"added": benchmark.add_trip(trip, places)}
