"""Command line entry points.

    uv run cutline ops list                         # every capability
    uv run cutline ops call best_journey origin="Holloway Road" destination="Kew Gardens"
    uv run cutline ops call check_bike_rule --json '{"line": "mildmay", ...}'
    uv run cutline auth pair --name my-bot          # one-time pairing code + link
    uv run cutline auth issue --name my-script      # token directly
    uv run cutline auth list | revoke <id-or-name>
    uv run cutline mcp                              # MCP over stdio (local agents)
    uv run cutline plan --from 51.5560,-0.1176 --to 51.5450,-0.0553 --at 2026-11-04T11:00
    uv run cutline scenarios                        # run scenarios.json, write results/
    uv run cutline bench --out NAME                 # routing benchmark (benchmarks/trips.json)
    uv run cutline timetable build                  # local timetable: newest NWR Schedule extract + TfL Tube/DLR
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

from .calendar import LONDON
from .model import BikeClass
from .report import render
from .search import PREFERENCES, Planner, SearchParams, compare_with_tfl

ROOT = Path(__file__).resolve().parent.parent


def _pt(s: str) -> tuple[float, float]:
    a, b = s.split(",")
    return float(a), float(b)


def _when(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=LONDON)


def _jsonable(o):
    if is_dataclass(o):
        return {k: _jsonable(v) for k, v in asdict(o).items() if k != "geometry"}
    if isinstance(o, Enum):
        return o.value
    if isinstance(o, datetime):
        return o.isoformat()
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items() if k != "geometry"}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return o


def run_one(name, o, d, when, bike, with_tfl=True, pace=1.0, preference="balanced", max_cycle=None):
    r = Planner(SearchParams(cycle_time_factor=pace, preference=preference, max_total_cycle_min=max_cycle)).plan(o, d, when, bike)
    cmp = compare_with_tfl(o, d, when, bike) if with_tfl else None
    return r, cmp, render(name, r, cmp)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="cutline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--from", dest="o", required=True, type=_pt)
    p.add_argument("--to", dest="d", required=True, type=_pt)
    p.add_argument("--at", required=True, type=_when, help="local Europe/London time, e.g. 2026-11-04T08:15")
    p.add_argument("--bike", default="conventional", choices=[b.value for b in BikeClass])
    p.add_argument("--no-tfl", action="store_true", help="skip the TfL planner comparison")
    p.add_argument("--pace", type=float, default=1.0, help="cycle time multiplier vs GraphHopper (1.2 = 20%% slower rider)")
    p.add_argument("--prefer", default="balanced", choices=list(PREFERENCES))
    p.add_argument("--max-cycle", type=float, default=None, help="hide options with more total cycling minutes")
    s = sub.add_parser("scenarios")
    s.add_argument("--only", nargs="*")
    s.add_argument("--pace", type=float, default=1.0)
    s.add_argument("--prefer", default="balanced", choices=list(PREFERENCES))
    s.add_argument("--out", default="scenarios", help="results file stem")
    o = sub.add_parser("ops", help="list or call any capability")
    osub = o.add_subparsers(dest="ops_cmd", required=True)
    ol = osub.add_parser("list")
    ol.add_argument("--schemas", action="store_true")
    oc = osub.add_parser("call")
    oc.add_argument("name")
    oc.add_argument("args", nargs="*", help="key=value (values parsed as JSON when possible)")
    oc.add_argument("--json", dest="json_args", help="all arguments as one JSON object")
    au = sub.add_parser("auth", help="manage tokens and pairing codes")
    asub = au.add_subparsers(dest="auth_cmd", required=True)
    for n in ("pair", "issue"):
        x = asub.add_parser(n)
        x.add_argument("--name", required=True)
        x.add_argument("--scopes", default="mcp,api")
        if n == "pair":
            x.add_argument("--ttl", type=int, default=15, help="minutes the code stays valid")
    asub.add_parser("list")
    rv = asub.add_parser("revoke")
    rv.add_argument("id_or_name")
    sub.add_parser("mcp", help="serve MCP over stdio")
    tt = sub.add_parser("timetable", help="local rail timetable")
    tt.add_argument("action", choices=["build", "status"])
    tt.add_argument("--source", help="schedule extract (.json.gz); default the newest under .cache/rdm/nwr-schedule")
    b = sub.add_parser("bench", help="run the routing benchmark (benchmarks/trips.json)")
    b.add_argument("--only", nargs="*")
    b.add_argument("--after", help="plan each trip on the first matching weekday after this date")
    b.add_argument("--offline", action="store_true", help="replay cached TfL answers only")
    b.add_argument("--out", default=None, help="also write results/bench-<OUT>.{md,json}")
    a = ap.parse_args(argv)

    if a.cmd == "ops":
        return _ops_cli(a)
    if a.cmd == "auth":
        return _auth_cli(a)
    if a.cmd == "mcp":
        from .mcp_server import main_stdio
        return main_stdio()
    if a.cmd == "bench":
        return _bench_cli(a)
    if a.cmd == "timetable":
        from . import timetable
        if a.action == "build":
            print(json.dumps(timetable.build(Path(a.source) if a.source else None), indent=1))
            print(json.dumps(timetable.build_tube(), indent=1))
        print(json.dumps(timetable.info(), indent=1, default=str))
        return

    if a.cmd == "plan":
        _, _, md = run_one("Ad-hoc journey", a.o, a.d, a.at, BikeClass(a.bike), not a.no_tfl, a.pace, a.prefer, a.max_cycle)
        print(md)
        return

    spec = json.loads((ROOT / "scenarios.json").read_text())
    places = {k: tuple(v["at"]) for k, v in spec["places"].items()}
    md_parts = [f"# Cutline spike results (cycle pace factor {a.pace})\n\nGenerated by `uv run cutline scenarios --pace {a.pace}`. Places: " +
                ", ".join(f"{k} = {v['label']} {tuple(v['at'])}" for k, v in spec["places"].items()) + "\n"]
    dump = []
    for sc in spec["scenarios"]:
        if a.only and sc["id"] not in a.only:
            continue
        o, d = places[sc["from"]], places[sc["to"]]
        when = _when(sc["at"])
        bike = BikeClass(sc.get("bike", "conventional"))
        title = f"{sc['id']}: {spec['places'][sc['from']]['label']} -> {spec['places'][sc['to']]['label']} - {sc['note']}"
        r, cmp, md = run_one(title, o, d, when, bike, pace=a.pace, preference=a.prefer)
        print(md, flush=True)
        md_parts.append(md)
        dump.append({"scenario": sc, "result": _jsonable(r), "tfl_comparison": _jsonable(cmp)})
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    (out / f"{a.out}.md").write_text("\n".join(md_parts))
    (out / f"{a.out}.json").write_text(json.dumps(dump, indent=1, default=str))


def _ops_cli(a) -> None:
    from .ops import call_op, list_ops
    if a.ops_cmd == "list":
        for o in list_ops():
            if a.schemas:
                print(json.dumps(o.describe(), indent=1))
            else:
                first = (o.description.splitlines() or [""])[0]
                print(f"{'*' if o.primary else ' '} {o.group:9} {o.name:22} {first}")
        return
    args = json.loads(a.json_args) if a.json_args else {}
    for kv in a.args:
        k, _, v = kv.partition("=")
        try:
            args[k] = json.loads(v)
        except json.JSONDecodeError:
            args[k] = v
    print(json.dumps(call_op(a.name, args), indent=1, default=str))


def _bench_cli(a) -> None:
    import os
    from datetime import date
    from . import benchmark
    if a.offline:
        os.environ["CUTLINE_OFFLINE"] = "1"
    res = benchmark.run(a.only, date.fromisoformat(a.after) if a.after else None)
    md = benchmark.render(res)
    print(md)
    if a.out:
        out = ROOT / "results"
        out.mkdir(exist_ok=True)
        (out / f"bench-{a.out}.md").write_text(md)
        (out / f"bench-{a.out}.json").write_text(json.dumps(res, indent=1, default=str))


def _auth_cli(a) -> None:
    from . import auth
    import os
    base = os.environ.get("CUTLINE_PUBLIC_URL", "http://100.99.26.117:8787").rstrip("/")
    scopes = tuple(x.strip() for x in getattr(a, "scopes", "mcp,api").split(",") if x.strip())
    if a.auth_cmd == "issue":
        tid, token = auth.issue_token(a.name, scopes)
        print(f"Token for {a.name} (id {tid}), shown once:\n{token}\n\nMCP: {base}/mcp  header: Authorization: Bearer {token}")
    elif a.auth_cmd == "pair":
        code, exp = auth.create_pairing(a.name, a.ttl, scopes)
        print(f"Pairing code for {a.name}: {code}  (single use, expires {exp:%H:%M} UTC)\n"
              f"Link for a person: {base}/pair?code={code}\n"
              f"For an agent:      curl -s -X POST {base}/auth/pair -H 'content-type: application/json' "
              f"-d '{{\"code\": \"{code}\"}}'")
    elif a.auth_cmd == "list":
        print(json.dumps(auth.list_tokens(), indent=1))
    elif a.auth_cmd == "revoke":
        print(f"revoked {auth.revoke(a.id_or_name)} token(s)")


if __name__ == "__main__":
    main()
