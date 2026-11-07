"""Render a search result as a rider-facing explanation plus an audit trail."""

from __future__ import annotations

from .calendar import LONDON
from .model import Candidate, Decision, TransitLeg
from .search import SearchResult, status_of

ICON = {Decision.ALLOWED: "OK", Decision.ALLOWED_BUT_NOT_GUARANTEED: "OK*",
        Decision.UNKNOWN: "??", Decision.NOT_ALLOWED: "NO"}


def _t(d) -> str:
    return d.astimezone(LONDON).strftime("%H:%M")


def _line(c: Candidate) -> str:
    if c.kind == "cycle_only":
        return f"Cycle only: leave {_t(c.depart)}, arrive {_t(c.arrive)} ({c.duration_min:.0f} min, all cycling)"
    transit = [l for l in c.legs if isinstance(l, TransitLeg)]
    route = " -> ".join(f"{l.line_name} {l.board.name.replace(' Rail Station','')} {_t(l.depart)} to {l.alight.name.replace(' Rail Station','')}" for l in transit)
    b = c.breakdown_min
    lb = f" (leave by {_t(c.leave_by)})" if c.leave_by and c.leave_by > c.depart else ""
    alt = f"; also {', '.join(c.alternatives)}" if c.alternatives else ""
    return (f"[{status_of(c)}{', estimated' if c.confidence == 'estimated' else ''}] Hybrid: leave {_t(c.depart)}{lb}, arrive {_t(c.arrive)} "
            f"(cycle {c.cycle_min:.0f} min, station {b['station']:.0f}, wait {b['wait']:.0f}, train {b['in_vehicle']:.0f}"
            + (f", change {b['interchange']:.0f}" if b.get('interchange') else "") + f") via {route}{alt}")


def render(name: str, r: SearchResult, tfl_cmp: dict | None = None) -> str:
    out = [f"### {name}", "",
           f"- When: {r.depart_at.astimezone(LONDON):%a %d %b %Y %H:%M} ({r.stats.get('day_type')}), bike: {r.bike.value}",
           f"- From {r.origin} to {r.destination}", ""]
    out.append(f"Ranked by **{r.params.preference.replace('_', ' ')}**:")
    for i, c in enumerate(r.options[:5], 1):
        out.append(f"{i}. {_line(c)}")
        for w in c.warnings:
            out.append(f"   - warning: {w}")
    rec = r.recommendation
    if r.rejected:
        out += ["", "Withheld (would-be options that fail the bike rules):"]
        for c in r.rejected[:3]:
            out.append(f"- arrive {_t(c.arrive)}: " + "; ".join(c.rejected_reasons))
    if r.later_legal:
        out += ["", "Earliest legal hybrid on the blocked corridor:"]
        for c in r.later_legal:
            out.append(f"- {_line(c)}")
    if rec and rec.kind == "hybrid":
        out += ["", "Top option, leg by leg:"] + [f"- {e}" for e in rec.explanation]
    if tfl_cmp is not None:
        out += ["", "TfL Journey Planner (cyclePreference=TakeOnTransport), re-checked by Cutline rules:"]
        for j in tfl_cmp["journeys"][:4]:
            flag = "" if j["cutline_decision"] in ("allowed", "allowed_but_not_guaranteed") else f"  **<- Cutline: {j['cutline_decision']}: {'; '.join(j['cutline_reasons'])}**"
            out.append(f"- {_t(j['depart'])}->{_t(j['arrive'])} ({j['duration_min']} min): {j['summary']}{flag}")
    s = r.stats
    if not s["origin_stations"] or not s["destination_stations"]:
        out += ["", f"No station within {r.params.max_access_min:.0f} cycling minutes has a line that the rule pack permits for a {r.bike.value} bike."]
    if s.get("timetable_errors"):
        out += ["", f"**Timetable source failed for {len(s['timetable_errors'])} station pair(s); no hybrid was invented for them** "
                f"(e.g. {s['timetable_errors'][0]})."]
    out += ["", f"<sub>search: {len(s['origin_stations'])} origin x {len(s['destination_stations'])} destination stations, "
            f"{s['pairs_after_bounds']} pairs after bounds, {s['timetable_calls']} timetable calls, {s['elapsed_s']} s, cycle pace factor {s.get('cycle_time_factor', 1.0)}</sub>", ""]
    return "\n".join(out)
