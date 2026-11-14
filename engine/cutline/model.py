"""Core data model for the spike.

Every object that influences a routing decision carries provenance so the
final explanation can cite the source, its retrieval/check date and the native
identifiers that were used. See docs/routing-design.md for the rationale.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class Decision(str, Enum):
    ALLOWED = "allowed"
    ALLOWED_BUT_NOT_GUARANTEED = "allowed_but_not_guaranteed"
    UNKNOWN = "unknown"
    NOT_ALLOWED = "not_allowed"

    @property
    def recommendable(self) -> bool:
        return self in (Decision.ALLOWED, Decision.ALLOWED_BUT_NOT_GUARANTEED)


# Ordering used when combining several decisions conjunctively (worst wins).
DECISION_SEVERITY = {
    Decision.ALLOWED: 0,
    Decision.ALLOWED_BUT_NOT_GUARANTEED: 1,
    Decision.UNKNOWN: 2,
    Decision.NOT_ALLOWED: 3,
}


def worst(decisions: list[Decision]) -> Decision:
    if not decisions:
        return Decision.UNKNOWN
    return max(decisions, key=DECISION_SEVERITY.__getitem__)


class BikeClass(str, Enum):
    CONVENTIONAL = "conventional"  # full-size, non-electric, non-folded
    EBIKE = "ebike"  # full-size, non-folded e-bike (incl. conversions)


@dataclass(frozen=True)
class Provenance:
    """Where a fact came from."""

    source: str  # e.g. "tfl-journey-planner", "graphhopper", "rule:tfl-overground-peak"
    retrieved_at: str  # ISO timestamp the data was fetched or the rule last checked
    detail: dict[str, Any] = field(default_factory=dict)  # URL, version, native IDs


@dataclass(frozen=True)
class Stop:
    """A station as identified by its native NaPTAN/TfL id (never by name)."""

    id: str
    name: str
    lat: float
    lon: float


@dataclass
class CycleLeg:
    from_name: str
    to_name: str
    distance_m: float
    duration_s: float
    geometry: list[tuple[float, float]]  # (lat, lon)
    provenance: Provenance


@dataclass
class TransitLeg:
    """A concrete scheduled service segment the rider would be on."""

    mode: str  # TfL mode id: overground, elizabeth-line, dlr, tube, national-rail
    line_id: str  # TfL line id: mildmay, thameslink, great-northern ...
    line_name: str
    direction: str  # destination text from the source
    board: Stop
    alight: Stop
    stops: list[Stop]  # full ordered calling list incl. board and alight
    depart: datetime  # local (Europe/London), aware
    arrive: datetime
    service_ref: str | None  # native train/trip id if the source has one
    provenance: Provenance
    disrupted: bool = False
    geometry: list[tuple[float, float]] = field(default_factory=list)  # (lat, lon) track
    estimated: bool = False  # times inferred from a reference day's timetable, not the requested day
    # The train's whole run when the source has it (local timetable): (stop id, arrive,
    # depart, calls_here). Lets rules anchored at a station outside the rider's leg use
    # the train's real time there instead of a guess.
    calls: list[tuple[str, datetime, datetime, bool]] | None = None
    live: dict | None = None  # layer 3: the matched live prediction for this train, when leaving soon


@dataclass
class RuleOutcome:
    rule_id: str
    effect: str  # "permit", "restrict", "ban", "exception", "capacity"
    result: str  # "applies", "does_not_apply", "indeterminate", "not_in_scope"
    reason: str
    source_url: str | None
    checked: str | None


@dataclass
class Eligibility:
    decision: Decision
    summary: str
    trace: list[RuleOutcome]
    # Best effort: when the strict decision is UNKNOWN only because a time is
    # missing, the decision obtained from estimated times (never shown as
    # confirmed; a definite NOT_ALLOWED is never softened).
    best_guess: Decision | None = None
    best_guess_reason: str | None = None


@dataclass
class Candidate:
    """A complete door-to-door option."""

    kind: str  # "cycle_only" | "hybrid"
    depart: datetime
    arrive: datetime
    legs: list[Any]  # CycleLeg | TransitLeg | StationStep
    decision: Decision
    explanation: list[str]
    generalized_cost_min: float
    breakdown_min: dict[str, float]
    rejected_reasons: list[str] = field(default_factory=list)
    leave_by: datetime | None = None  # latest departure from the origin that still makes the train
    cycle_min: float = 0.0
    cycle_km: float = 0.0
    changes: int = 0
    confidence: str = "scheduled"  # routed | scheduled | estimated
    warnings: list[str] = field(default_factory=list)
    alternatives: list[str] = field(default_factory=list)  # other departure times on the same route

    @property
    def duration_min(self) -> float:
        return (self.arrive - self.depart).total_seconds() / 60


@dataclass
class StationStep:
    """Time spent getting a bike into/out of/through a station.

    Station traversal is modelled separately from legal carriage: it never
    makes a leg legal, it only adds time and caveats.
    """

    station: Stop
    kind: str  # "enter" | "exit" | "interchange" | "wait"
    minutes: float
    note: str
