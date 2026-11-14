"""JSON shapes shared by every adapter (app API, ops, MCP, CLI).

``option_json`` is the full shape the mobile app renders. ``option_brief`` is
a compact, token-cheap shape for agents: human-readable steps, no polylines.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from .adapters import tfl
from .calendar import LONDON
from .eligibility import load_rules
from .model import Candidate, CycleLeg, Eligibility, StationStep, TransitLeg
from .search import shown_span, status_of

LINE_COLOURS = {
    # London Overground lines (2024 names), approximate brand colours
    "liberty": "#61686B", "lioness": "#FAA61A", "mildmay": "#2E6BB4", "suffragette": "#4BA84F",
    "weaver": "#8B2E5A", "windrush": "#E1251B",
    "bakerloo": "#B36305", "central": "#E32017", "circle": "#FFD300", "district": "#00782A",
    "hammersmith-city": "#F3A9BB", "jubilee": "#A0A5A9", "metropolitan": "#9B0056", "northern": "#000000",
    "piccadilly": "#003688", "victoria": "#0098D4", "waterloo-city": "#95CDBA",
    "elizabeth": "#6950A1", "dlr": "#00A4A7", "thameslink": "#D7006D", "great-northern": "#1C3F94",
}
CYCLE_COLOUR = "#1E9E5A"


# ----------------------------------------------------------- serialisation
def iso(d: datetime | None) -> str | None:
    return d.astimezone(LONDON).isoformat(timespec="minutes") if d else None


def decimate(pts, max_points=400):
    pts = list(pts)
    step = max(1, len(pts) // max_points)
    out = pts[::step]
    if pts and out[-1] != pts[-1]:
        out.append(pts[-1])
    return [[round(a, 5), round(b, 5)] for a, b in out]


def rule_sources(el: Eligibility) -> list[dict]:
    srcs = load_rules()["sources"]
    seen, out = set(), []
    for t in el.trace:
        if t.source_url and t.source_url not in seen and t.result in ("applies", "overridden", "does_not_apply"):
            seen.add(t.source_url)
            title = next((s["publisher"] + ": " + s["title"] for s in srcs.values() if s["url"] == t.source_url), t.source_url)
            out.append({"title": title, "url": t.source_url, "checked": t.checked})
    return out


def leg_json(l, facilities: dict) -> dict | None:
    if isinstance(l, CycleLeg):
        return {"type": "cycle", "from": l.from_name, "to": l.to_name, "minutes": round(l.duration_s / 60, 1),
                "km": round(l.distance_m / 1000, 2), "colour": CYCLE_COLOUR, "polyline": decimate(l.geometry),
                "source": {"engine": l.provenance.detail.get("engine"), "version": l.provenance.detail.get("version"),
                           "osm_data_date": l.provenance.detail.get("osm_data_date"),
                           "attribution": "© OpenStreetMap contributors"}}
    if isinstance(l, StationStep):
        if l.kind == "wait" and l.minutes < 0.5:
            return None
        return {"type": "station", "kind": l.kind, "station": l.station.name, "station_id": l.station.id,
                "minutes": round(l.minutes, 1), "note": l.note, "facilities": facilities.get(l.station.id)}
    if isinstance(l, TransitLeg):
        return {"type": "train", "mode": l.mode, "line_id": l.line_id, "line_name": l.line_name,
                "colour": LINE_COLOURS.get(l.line_id, "#1C3F94"), "direction": l.direction,
                "from": l.board.name, "from_id": l.board.id, "to": l.alight.name, "to_id": l.alight.id,
                "depart": iso(l.depart), "arrive": iso(l.arrive), "stops": len(l.stops) - 1,
                "estimated": l.estimated, "disrupted": l.disrupted, "live": l.live,
                "polyline": decimate(l.geometry) or [[s.lat, s.lon] for s in l.stops],
                "timetable_source": {"source": l.provenance.source, "retrieved_at": l.provenance.retrieved_at,
                                     "estimated_from": l.provenance.detail.get("estimated_from")}}
    return None


def option_json(c: Candidate, facilities: dict) -> dict:
    legs, rules = [], []
    pending_train = None
    for l in c.legs:
        if isinstance(l, Eligibility):
            target = pending_train if pending_train is not None else (legs[-1] if legs else None)
            if target is not None and target.get("type") == "train" and "bike_rule" not in target:
                target["bike_rule"] = {"decision": l.decision.value, "summary": l.summary,
                                       "best_guess": l.best_guess.value if l.best_guess else None,
                                       "best_guess_reason": l.best_guess_reason, "sources": rule_sources(l)}
            else:
                rules.append({"decision": l.decision.value, "summary": l.summary, "sources": rule_sources(l)})
            continue
        j = leg_json(l, facilities)
        if j:
            legs.append(j)
            pending_train = j if j["type"] == "train" else None
    trains = [l for l in c.legs if isinstance(l, TransitLeg)]
    start = c.leave_by if (c.kind == "hybrid" and c.leave_by and c.leave_by > c.depart) else c.depart
    if start is c.leave_by and c.kind == "hybrid":
        # Rider leaves at leave_by, so there is no platform wait to show.
        legs = [l for l in legs if not (l.get("type") == "station" and l.get("kind") == "wait")]
        c.breakdown_min["wait"] = 0.0
    leave, arrive, total = shown_span(start, c.arrive, c.kind == "cycle_only")
    title = "Cycle all the way" if c.kind == "cycle_only" else " + ".join(dict.fromkeys(t.line_name for t in trains))
    return {
        "id": "|".join(f"{t.line_id}:{t.board.id}:{t.alight.id}:{t.depart:%H%M}" for t in trains) or "cycle",
        "kind": c.kind, "title": title, "status": status_of(c), "confidence": c.confidence,
        "leave_by": iso(leave), "arrive": iso(arrive), "duration_min": total,
        "cycle_min": round(c.cycle_min), "cycle_km": round(c.cycle_km, 1), "changes": c.changes,
        "wait_min": round(c.breakdown_min.get("wait", 0)), "train_min": round(c.breakdown_min.get("in_vehicle", 0)),
        "station_min": round(c.breakdown_min.get("station", 0)),
        "score": round(c.generalized_cost_min, 1),
        "warnings": c.warnings, "reasons": c.rejected_reasons, "other_departures": c.alternatives,
        "legs": legs, "interchange_rules": rules,
    }


def facilities_for(cands: list[Candidate]) -> dict:
    ids = sorted({s.station.id for c in cands for s in c.legs if isinstance(s, StationStep) and s.kind in ("enter", "exit")})
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(lambda i: (i, tfl.station_facilities(i)), ids))
    return {i: f for i, f in res if f}


STATUS_TEXT = {
    "allowed": "bike allowed",
    "not_guaranteed": "bike allowed, space not guaranteed",
    "uncertain": "probably allowed (train timing estimated)",
    "unchecked": "bike rules not checked for this operator",
    "likely_not_allowed": "probably not allowed",
    "not_allowed": "not allowed",
}


def _hm(iso_s: str | None) -> str:
    return iso_s[11:16] if iso_s else "?"


def option_brief(c: Candidate, rank: int | None = None, facilities: dict | None = None,
                 include_legs: bool = False, include_geometry: bool = False,
                 labels: tuple[str, str] | None = None) -> dict:
    """Compact option for agents: numbers, a one-line summary and plain-English steps."""
    full = option_json(c, facilities or {})
    name = {"Start": labels[0], "Destination": labels[1]} if labels else {}
    steps = []
    for l in full["legs"]:
        if l["type"] == "cycle":
            if l["minutes"] < 0.5:
                continue
            steps.append(f"Cycle {round(l['minutes'])} min ({l['km']} km) from {name.get(l['from'], l['from'])} "
                         f"to {name.get(l['to'], l['to'])}")
        elif l["type"] == "station" and l["kind"] in ("enter", "exit", "interchange"):
            verb = {"enter": "Enter", "exit": "Exit", "interchange": "Change trains at"}[l["kind"]]
            steps.append(f"{verb} {l['station']} ({round(l['minutes'])} min with the bike)")
        elif l["type"] == "train":
            r = l.get("bike_rule") or {}
            steps.append(f"{l['line_name']} {_hm(l['depart'])} {l['from']} -> {_hm(l['arrive'])} {l['to']} "
                         f"({l['stops']} stops{', estimated time' if l['estimated'] else ''}); bike: {r.get('decision', '?')}")
    trains = " + ".join(dict.fromkeys(l["line_name"] for l in full["legs"] if l["type"] == "train")) or "cycle only"
    out = {
        "rank": rank, "id": full["id"], "kind": full["kind"], "title": full["title"],
        "status": full["status"], "status_text": STATUS_TEXT.get(full["status"], full["status"]),
        "confidence": full["confidence"],
        "leave_by": full["leave_by"], "arrive": full["arrive"], "duration_min": full["duration_min"],
        "cycle_min": full["cycle_min"], "cycle_km": full["cycle_km"], "train_min": full["train_min"],
        "changes": full["changes"],
        "summary": (f"Leave {_hm(full['leave_by'])}, arrive {_hm(full['arrive'])} ({full['duration_min']} min): "
                    f"{trains}; {full['cycle_min']} min cycling ({full['cycle_km']} km)"
                    + (f", {full['changes']} change(s)" if full["changes"] else "")
                    + f". {STATUS_TEXT.get(full['status'], full['status']).capitalize()}."),
        "steps": steps, "warnings": full["warnings"], "not_possible_because": full["reasons"],
        "other_departures": full["other_departures"],
        "sources": sorted({s["url"] for l in full["legs"] if l["type"] == "train"
                           for s in (l.get("bike_rule") or {}).get("sources", [])}),
    }
    if include_legs:
        legs = full["legs"]
        if not include_geometry:
            legs = [{k: v for k, v in l.items() if k != "polyline"} for l in legs]
        out["legs"] = legs
    return out
