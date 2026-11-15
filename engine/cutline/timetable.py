"""Local rail timetable from Network Rail's schedule (Rail Data Marketplace, NWR Schedule).

Layers (docs/decisions/0010-local-timetable-layers.md):

* **Day's timetable.** Every train running on the date: permanent schedules with
  Network Rail's short-term overlays, new trains and cancellations applied. That
  covers planned works on National Rail, Overground and the Elizabeth line.
* **Typical timetable.** Beyond the file's horizon, the same weekday's trains
  from the nearest covered day, marked *estimated*.

``build`` turns the daily JSON extract into a compact pickle of the trains that
call at two or more stations in the London area. ``day`` resolves one date.
``find_journeys`` lists station-to-station journeys with at most one change, for
many origin and destination stations at once, so the planner needs no per-pair
calls for these lines.

Station identity is NaPTAN: a rail station's NaPTAN id is ``910G`` + its TIPLOC.
"""

from __future__ import annotations

import gzip
import json
import math
import pickle
import threading
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from .calendar import LONDON, bank_holidays
from .log import log

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / ".cache" / "rdm" / "nwr-schedule"
STORE = ROOT / ".cache" / "timetable" / "nr.pickle"
FORMAT = 6

LONDON_CENTRE = (51.5074, -0.1278)
LONDON_RADIUS_KM = 40.0  # a train is kept when it calls at two stations within this

# Operator (ATOC code) -> (TfL mode, TfL line id). Overground's six lines share "LO"
# and are told apart by the stations they call at. Underground trains on Network Rail
# track ("LT") are left to the Tube timetable.
OPERATORS = {
    "XR": ("elizabeth-line", "elizabeth"), "TL": ("national-rail", "thameslink"),
    "GN": ("national-rail", "great-northern"), "SN": ("national-rail", "southern"),
    "SE": ("national-rail", "southeastern"), "SW": ("national-rail", "south-western-railway"),
    "GW": ("national-rail", "great-western-railway"), "LE": ("national-rail", "greater-anglia"),
    "CC": ("national-rail", "c2c"), "CH": ("national-rail", "chiltern-railways"),
    "HX": ("national-rail", "heathrow-express"), "GX": ("national-rail", "gatwick-express"),
    "LM": ("national-rail", "west-midlands-trains"), "VT": ("national-rail", "avanti-west-coast"),
    "GR": ("national-rail", "london-north-eastern-railway"), "EM": ("national-rail", "east-midlands-railway"),
    "XC": ("national-rail", "crosscountry"), "GC": ("national-rail", "grand-central"),
    "HT": ("national-rail", "hull-trains"), "LD": ("national-rail", "lumo"),
}
OVERGROUND_LINES = ("liberty", "lioness", "mildmay", "suffragette", "weaver", "windrush")
NOT_TRAINS = {"B", "5", "S", "4", "F", "2", "T", "3"}  # buses, ships, freight, trips
STP_RANK = {"P": 0, "O": 1, "N": 1, "C": 1}


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _mins(s: str | None) -> float | None:
    if not s or not s.strip():
        return None
    return int(s[:2]) * 60 + int(s[2:4]) + (0.5 if s.endswith("H") else 0)


# ------------------------------------------------------------------- build
def latest_source() -> Path | None:
    files = sorted(SOURCE_DIR.glob("*/CIF_ALL_FULL_DAILY_toc-full.json.gz"))
    return files[-1] if files else None


def build(src: Path | None = None, out: Path = STORE) -> dict:
    """Parse the full daily extract into the compact store. About 30 s."""
    from .adapters import tfl
    src = src or latest_source()
    if not src:
        raise FileNotFoundError(f"no schedule extract under {SOURCE_DIR}")
    stations = {e["stop"].id: e for e in tfl.station_index() if e["stop"].id.startswith("910G")}
    london = {sid for sid, e in stations.items() if _km((e["stop"].lat, e["stop"].lon), LONDON_CENTRE) <= LONDON_RADIUS_KM}
    over = {l: {sid for sid, e in stations.items() if l in e["lines"]} for l in OVERGROUND_LINES}
    header, schedules, cancels, unmapped = {}, [], {}, {}
    tiplocs: dict[str, dict] = {}
    to_naptan: dict[str, str] | None = None
    with gzip.open(src, "rt") as fh:
        for line in fh:
            rec = json.loads(line)
            kind = next(iter(rec))
            if kind == "JsonTimetableV1":
                header = rec[kind]
                continue
            if kind == "TiplocV1":
                tiplocs[rec[kind]["tiploc_code"]] = rec[kind]
                continue
            if kind != "JsonScheduleV1":
                continue
            if to_naptan is None:
                to_naptan = _tiploc_map(tiplocs, stations)
            s = rec[kind]
            if s.get("transaction_type", "Create") != "Create":
                continue
            span = (s["schedule_start_date"], s["schedule_end_date"], s["schedule_days_runs"])
            if s["CIF_stp_indicator"] == "C":
                cancels.setdefault(s["CIF_train_uid"], []).append(span)
                continue
            if s.get("train_status") in NOT_TRAINS or s.get("atoc_code") not in OPERATORS | {"LO": None}:
                continue
            seg = s.get("schedule_segment") or {}
            calls = []
            for loc in seg.get("schedule_location") or []:
                sid = to_naptan.get(loc["tiploc_code"], "")
                arr, dep = _mins(loc.get("public_arrival")), _mins(loc.get("public_departure"))
                passing = _mins(loc.get("pass"))
                if sid not in stations:
                    if arr is not None or dep is not None:
                        unmapped[loc["tiploc_code"]] = unmapped.get(loc["tiploc_code"], 0) + 1
                    continue
                if arr is None and dep is None:
                    if passing is None:
                        continue
                    calls.append((sid, passing, passing, False, None))
                else:
                    calls.append((sid, arr if arr is not None else dep, dep if dep is not None else arr, True,
                                  loc.get("platform")))
            if sum(1 for c in calls if c[3] and c[0] in london) < 2:
                continue
            # Times past midnight run on into the next day.
            fixed, base, last = [], 0, -1
            for sid, a, d, is_call, plat in calls:
                if a + base < last - 720:
                    base += 1440
                a2 = a + base
                if d + base < a2 - 720:
                    d += 1440
                fixed.append((sid, a2, d + base, is_call, plat))
                last = d + base
            atoc = s["atoc_code"]
            if atoc == "LO":
                ids = [c[0] for c in fixed if c[3]]
                line_id = max(OVERGROUND_LINES, key=lambda l: (sum(i in over[l] for i in ids), -len(over[l])))
                mode = "overground"
            else:
                mode, line_id = OPERATORS[atoc]
            schedules.append({
                "uid": s["CIF_train_uid"], "stp": s["CIF_stp_indicator"], "start": span[0], "end": span[1],
                "days": span[2], "bh_x": s.get("CIF_bank_holiday_running") == "X", "atoc": atoc,
                "mode": mode, "line": line_id, "headcode": seg.get("signalling_id"), "calls": fixed,
            })
    meta = {"format": FORMAT, "source_file": str(src.relative_to(ROOT)), "sequence": header.get("Metadata", {}).get("sequence"),
            "extract_timestamp": datetime.fromtimestamp(header.get("timestamp", 0), timezone.utc).isoformat(),
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "trains": len(schedules),
            "unmapped_top": sorted(unmapped.items(), key=lambda kv: -kv[1])[:15]}
    crs = {}  # NaPTAN -> CRS, for National Rail's live departure boards
    for code, t in tiplocs.items():
        sid = (to_naptan or {}).get(code)
        if sid and t.get("crs_code") and (code == sid[4:] or sid not in crs):
            crs[sid] = t["crs_code"]
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump({"meta": meta, "schedules": schedules, "cancels": cancels, "crs": crs}, fh, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(out)
    for f in (_load, _index, coverage, covered_stations, day):
        f.cache_clear()
    log.info("timetable built: %s trains from %s", len(schedules), src.name)
    return meta


_QUALIFIERS = (" ELL", " (E)", " (W)", " LL", " HL", " NLL", " LOW L", " HIGH L", " SL", " ML", " DC",
               " LOW LEVEL", " HIGH LEVEL", " PLATS 0-2")


def _norm_desc(d: str) -> str:
    d = d.upper().replace(".", "").replace(" AND ", " & ").strip()
    changed = True
    while changed:
        changed = False
        for q in _QUALIFIERS:
            if d.endswith(q):
                d, changed = d[: -len(q)], True
    return d


def _closest(code: str, sids: set[str]) -> str:
    def shared(sid):
        n = 0
        for a, b in zip(sid[4:], code):
            if a != b:
                break
            n += 1
        return (-n, len(sid), sid)
    return min(sids, key=shared)


def _tiploc_map(tiplocs: dict[str, dict], stations: dict) -> dict[str, str]:
    """TIPLOC -> NaPTAN. A station's NaPTAN id is 910G + one of its TIPLOCs. Its other
    TIPLOCs (platform groups: HIGHBYA at Highbury & Islington, LNDNBDE at London Bridge)
    share its STANOX or its timetable name."""
    out = {sid[4:]: sid for sid in stations}
    by_stanox: dict[str, set[str]] = {}
    by_desc: dict[str, set[str]] = {}
    for sid in stations:
        t = tiplocs.get(sid[4:])
        if not t:
            continue
        if t.get("stanox"):
            by_stanox.setdefault(t["stanox"], set()).add(sid)
        if t.get("tps_description"):
            by_desc.setdefault(_norm_desc(t["tps_description"]), set()).add(sid)
    for code, t in tiplocs.items():
        if code in out:
            continue
        hit = by_stanox.get(t.get("stanox") or "") or by_desc.get(_norm_desc(t.get("tps_description") or ""))
        if hit:
            out[code] = _closest(code, hit)  # several ids for one station (Clapham Junction): nearest code
    return out


@lru_cache(maxsize=1)
def _load() -> dict | None:
    if not STORE.exists():
        src = latest_source()
        if not src:
            return None
        build(src)
    with open(STORE, "rb") as fh:
        data = pickle.load(fh)
    if data["meta"].get("format") != FORMAT:
        build(latest_source())
        with open(STORE, "rb") as fh:
            data = pickle.load(fh)
    return data


def info() -> dict | None:
    data = _load()
    if not data:
        return None
    m = data["meta"]
    first, last = coverage()
    tube = _load_tube()
    t = tube["meta"] if tube else None
    return m | {"covers": [first.isoformat(), last.isoformat()] if first else None,
                "tube": t and {k: t[k] for k in ("built_at", "journeys", "lines", "errors")},
                "summary": f"Network Rail schedule extract {m['extract_timestamp'][:10]} (sequence {m['sequence']}), "
                           f"{m['trains']} London-area trains, day-specific to {last}"
                           + (f"; Tube and DLR typical timetables from TfL ({t['built_at'][:10]})" if t else "")}


# --------------------------------------------------------- Tube and DLR
TUBE_STORE = ROOT / ".cache" / "timetable" / "tube.pickle"
TUBE_MAX_AGE_DAYS = 7
# Lines with at least one section where the rules can allow a bike. Victoria and
# Waterloo & City never can, so they are not fetched.
TUBE_LINES = ("bakerloo", "central", "circle", "district", "hammersmith-city", "jubilee", "metropolitan",
              "northern", "piccadilly", "dlr")


def _day_types(name: str) -> set[str]:
    """TfL schedule names -> weekday keys ('0'..'6', 'hol')."""
    n = name.lower()
    out = set()
    if "monday - friday" in n:
        out |= {"0", "1", "2", "3", "4"}
    if "monday - thursday" in n:
        out |= {"0", "1", "2", "3"}
    if n.startswith("friday") or n == "friday":
        out.add("4")
    if "saturday" in n:
        out.add("5")
    if "sunday" in n:
        out.add("6")
    if "public holiday" in n:
        out.add("hol")
    return out


def build_tube(out: Path = TUBE_STORE) -> dict:
    """Typical Tube and DLR timetables from TfL (Line/{id}/Timetable from every route start).
    About 80 calls, cached for a week. TfL's timetables carry no planned closures:
    those come from TfL status for the date (layer 2)."""
    from .adapters import tfl
    from .http import get_json
    patterns = []  # (line, mode, direction, start stop, [(stop, offset)], {day key: [minutes]}, schedule names)
    errors = []
    retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for line in TUBE_LINES:
        mode = "dlr" if line == "dlr" else "tube"
        for direction in ("outbound", "inbound"):
            seq, _ = get_json(tfl._url(f"/Line/{line}/Route/Sequence/{direction}"), max_age_s=TUBE_MAX_AGE_DAYS * 86400)
            if not isinstance(seq, dict) or "orderedLineRoutes" not in seq:
                errors.append(f"{line} {direction}: no route sequence")
                continue
            for start in sorted({r["naptanIds"][0] for r in seq["orderedLineRoutes"] if r.get("naptanIds")}):
                body, meta = get_json(tfl._url(f"/Line/{line}/Timetable/{start}", {"direction": direction}),
                                      max_age_s=TUBE_MAX_AGE_DAYS * 86400, timeout=30)
                tt_ = body.get("timetable") if isinstance(body, dict) else None
                if not tt_:
                    errors.append(f"{line} {direction} from {start}: no timetable")
                    continue
                for route in tt_.get("routes", []):
                    intervals = {int(si["id"]): [(start, 0.0)] + [(iv["stopId"], float(iv["timeToArrival"]))
                                                                   for iv in si["intervals"]]
                                 for si in route.get("stationIntervals", [])}
                    for sch in route.get("schedules", []):
                        keys = _day_types(sch["name"])
                        for kj in sch.get("knownJourneys", []):
                            pat = intervals.get(int(kj["intervalId"]))
                            if pat:
                                patterns.append((line, mode, direction, sch["name"], tuple(sorted(keys)),
                                                 int(kj["hour"]) * 60 + int(kj["minute"]), pat))
    meta = {"format": FORMAT, "built_at": retrieved, "journeys": len(patterns), "lines": list(TUBE_LINES),
            "errors": errors, "source": "TfL Unified API Line/{id}/Timetable"}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump({"meta": meta, "journeys": patterns}, fh, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(out)
    for f in (_load_tube, covered_stations, day):
        f.cache_clear()
    log.info("tube timetable built: %d journeys, %d errors", len(patterns), len(errors))
    return meta


@lru_cache(maxsize=1)
def _load_tube() -> dict | None:
    if not TUBE_STORE.exists():
        return None
    with open(TUBE_STORE, "rb") as fh:
        data = pickle.load(fh)
    return data if data["meta"].get("format") == FORMAT else None


def tube_stale() -> bool:
    data = _load_tube()
    if not data:
        return True
    age = datetime.now(timezone.utc) - datetime.fromisoformat(data["meta"]["built_at"])
    return age > timedelta(days=TUBE_MAX_AGE_DAYS)


def _tube_trips(d: date, shift: float) -> list["Trip"]:
    data = _load_tube()
    if not data:
        return []
    hols, _ = bank_holidays()
    if d in hols:
        names = {j[3] for j in data["journeys"] if "hol" in j[4]}
        want = (lambda j: "hol" in j[4]) if names else (lambda j: "6" in j[4])
    else:
        wd = str(d.weekday())
        want = lambda j: wd in j[4]
    built = data["meta"]["built_at"][:10]
    out = []
    for line, mode, direction, sched, _, dep, pat in data["journeys"]:
        if not want((line, mode, direction, sched, _)):
            continue
        times = [dep + off + shift for _, off in pat]
        uid = f"tfl:{line}:{pat[0][0]}:{dep}:{pat[-1][0]}"
        out.append(Trip(uid, "P", mode, line, None, [st for st, _ in pat], times, list(times), [True] * len(pat),
                        [None] * len(pat), (built, sched)))
    return out


# ----------------------------------------------------------- one day
@dataclass
class Trip:
    uid: str
    stp: str
    mode: str
    line: str
    headcode: str | None
    stops: list[str]
    arr: list[float]        # minutes after the day's midnight
    dep: list[float]
    is_call: list[bool]
    platform: list[str | None]
    valid: tuple[str, str]  # schedule start and end dates
    atoc: str | None = None  # National Rail operator code (None for Tube and DLR)


@dataclass
class Day:
    date: date
    trips: list[Trip]
    by_stop: dict[str, list[tuple[float, int, int]]]  # stop -> sorted (dep, trip, pos); calls only
    estimated_from: date | None = None                 # typical day used when the date is beyond the data
    first_dep: dict[str, list[float]] = field(default_factory=dict)


def _runs(span: tuple[str, str, str], d: date) -> bool:
    return span[0] <= d.isoformat() <= span[1] and span[2][d.weekday()] == "1"


@lru_cache(maxsize=1)
def _index() -> list[tuple[int, int, int, bool, int, str, dict]]:
    """Schedules as (first day, last day, weekday bits, not on bank holidays, STP rank, uid,
    schedule) with ordinal dates, so resolving a day is integer comparisons."""
    out = []
    for s in _load()["schedules"]:
        bits = sum(1 << i for i, ch in enumerate(s["days"]) if ch == "1")
        out.append((date.fromisoformat(s["start"]).toordinal(), date.fromisoformat(s["end"]).toordinal(), bits,
                    s["bh_x"], STP_RANK[s["stp"]], s["uid"], s))
    return out


def _resolve(d: date) -> list[dict]:
    data = _load()
    hols, _ = bank_holidays()
    o, bit, hol = d.toordinal(), 1 << d.weekday(), d in hols
    best: dict[str, tuple[int, dict]] = {}
    for start, end, bits, bh_x, rank, uid, s in _index():
        if start <= o <= end and bits & bit and not (bh_x and hol):
            if uid not in best or rank > best[uid][0]:
                best[uid] = (rank, s)
    out = []
    for uid, (_, s) in best.items():
        if s["stp"] == "P" and any(_runs(c, d) for c in data["cancels"].get(uid, [])):
            continue  # cancelled for this date (planned works)
        out.append(s)
    return out


@lru_cache(maxsize=1)
def coverage() -> tuple[date | None, date | None]:
    """First and last dates with a full day's timetable in the store: the day before the
    count of permanent trains falls below 60% of the first week's (the next timetable
    change has not been published yet)."""
    data = _load()
    if not data:
        return None, None
    first = date.fromisoformat(data["meta"]["extract_timestamp"][:10])
    f0, span = first.toordinal(), 400
    diff = [0] * (span + 2)
    for start, end, bits, _, rank, _, _ in _index():
        if rank:
            continue
        lo, hi = max(start, f0) - f0, min(end, f0 + span) - f0
        if lo > hi:
            continue
        for k in range(lo, min(lo + 7, hi + 1)):  # first run on each weekday, then every 7 days
            if bits & (1 << ((f0 + k - 1) % 7)):  # date.fromordinal(n).weekday() == (n - 1) % 7
                for j in range(k, hi + 1, 7):
                    diff[j] += 1
    base = diff[:7]
    last = first
    for k in range(7, span, 7):
        if any(diff[k + i] < 0.6 * base[i] for i in range(7)):
            break
        last = first + timedelta(days=k + 6)
    return first, last


_day_lock = threading.Lock()


@lru_cache(maxsize=6)
def day(d: date) -> Day | None:
    """Every London-area train running on ``d``, plus the previous day's trains still
    running after midnight. Beyond the data, the nearest same weekday, estimated."""
    with _day_lock:
        if _load() is None:
            return None
        first, last = coverage()
        estimated_from = None
        use = d
        hols, _ = bank_holidays()
        if d < first or d > last:
            want = 6 if d in hols else d.weekday()
            use = next(first + timedelta(days=k) for k in range(1, 15)
                       if (first + timedelta(days=k)).weekday() == want and (first + timedelta(days=k)) not in hols)
            estimated_from = use
        trips = [_trip(s, 0) for s in _resolve(use)]
        trips += [t for s in _resolve(use - timedelta(days=1)) if (t := _trip(s, -1440)) and max(t.dep) >= 0]
        trips += _tube_trips(d, 0)
        trips += [t for t in _tube_trips(d - timedelta(days=1), -1440) if max(t.dep) >= 0]
        by_stop: dict[str, list] = {}
        for i, t in enumerate(trips):
            for p, sid in enumerate(t.stops):
                if t.is_call[p] and p < len(t.stops) - 1:
                    by_stop.setdefault(sid, []).append((t.dep[p], i, p))
        for v in by_stop.values():
            v.sort()
        return Day(d, trips, by_stop, estimated_from)


def _trip(s: dict, shift: float) -> Trip:
    c = s["calls"]
    return Trip(s["uid"], s["stp"], s["mode"], s["line"], s["headcode"], [x[0] for x in c],
                [x[1] + shift for x in c], [x[2] + shift for x in c], [x[3] for x in c], [x[4] for x in c],
                (s["start"], s["end"]), s.get("atoc"))


# ----------------------------------------------------------- journeys
@dataclass
class Hop:
    trip: int
    board: int   # position in the trip
    alight: int


def find_journeys(dy: Day, ready: dict[str, float], dests: set[str], boardable, *, max_changes: int = 1,
                  window_min: float = 70, per_route: int = 4, transfer_window_min: float = 40,
                  neighbours=None) -> list[list[Hop]]:
    """Station-to-station journeys with at most ``max_changes`` changes.

    ``ready``: origin station -> earliest minute (after the day's midnight) a rider can
    board there. ``boardable(trip, stop)`` says whether the rules could ever let the
    bike on that line there (a cheap pre-check; the full rules run on every result).
    ``neighbours(stop)`` lists (other_stop, change_minutes) including the stop itself.
    Keeps the first ``per_route`` departures of each route (same lines, same stations)."""
    neighbours = neighbours or (lambda s: [(s, 5.0)])
    trips = dy.trips
    found: dict[tuple, list[tuple[float, list[Hop]]]] = {}

    def keep(hops: list[Hop]) -> None:
        sig = tuple((trips[h.trip].line, trips[h.trip].stops[h.board], trips[h.trip].stops[h.alight]) for h in hops)
        lst = found.setdefault(sig, [])
        dep = trips[hops[0].trip].dep[hops[0].board]
        if any(abs(d - dep) < 0.01 for d, _ in lst):
            return
        lst.append((dep, hops))

    reach: dict[tuple[str, str], list[tuple[float, Hop]]] = {}
    for o, r in ready.items():
        deps = dy.by_stop.get(o, [])
        for dep, ti, pos in deps[bisect_left(deps, (r, -1, -1)):]:
            if dep > r + window_min:
                break
            t = trips[ti]
            if not boardable(t, o):
                continue
            for j in range(pos + 1, len(t.stops)):
                if not t.is_call[j]:
                    continue
                sid = t.stops[j]
                if sid == o:
                    break
                if sid in dests:
                    keep([Hop(ti, pos, j)])
                if max_changes:
                    lst = reach.setdefault((o, sid), [])
                    if len(lst) < 3:
                        lst.append((t.arr[j], Hop(ti, pos, j)))
    if max_changes:
        serves_dest = {}
        for (o, p), arrivals in reach.items():
            for arr, h1 in arrivals:
                t1 = trips[h1.trip]
                for q, change in neighbours(p):
                    if q == o or ready.get(q, 1e9) <= ready[o]:
                        continue  # riding straight to the change station is no slower
                    deps = dy.by_stop.get(q, [])
                    lo = arr + change
                    for dep, ti, pos in deps[bisect_left(deps, (lo, -1, -1)):]:
                        if dep > lo + transfer_window_min:
                            break
                        if ti == h1.trip:
                            continue
                        t2 = trips[ti]
                        if t2.line == t1.line and t2.stops[pos + 1:pos + 2] == t1.stops[h1.alight - 1:h1.alight]:
                            continue  # doubling back the way the first train came
                        ds = serves_dest.get(ti)
                        if ds is None:
                            ds = serves_dest[ti] = [k for k, s in enumerate(t2.stops) if s in dests and t2.is_call[k]]
                        later = [k for k in ds if k > pos]
                        if not later or not boardable(t2, q):
                            continue
                        for k in later:
                            if t2.stops[k] in (o, p):
                                continue
                            keep([h1, Hop(ti, pos, k)])
    # Per station pair, drop a journey when another leaves at most ``slack`` minutes
    # earlier (or later), arrives no later and changes no more often: a change that
    # saves nothing, or a train that waits for the same connection.
    by_pair: dict[tuple[str, str], list] = {}
    for lst in found.values():
        for dep, hops in lst:
            t_last = trips[hops[-1].trip]
            key = (trips[hops[0].trip].stops[hops[0].board], t_last.stops[hops[-1].alight])
            by_pair.setdefault(key, []).append((dep, t_last.arr[hops[-1].alight], len(hops), hops))
    slack = 10.0
    keep_ids = set()
    for js in by_pair.values():
        for j in js:
            dep, arr, n, _ = j
            if not any(k is not j and k[0] >= dep - slack and k[1] <= arr and k[2] <= n
                       and (k[1] < arr or k[2] < n or k[0] > dep) for k in js):
                keep_ids.add(id(j[3]))
    out = []
    for lst in found.values():
        kept = sorted((x for x in lst if id(x[1]) in keep_ids), key=lambda x: x[0])
        out += [h for _, h in kept[:per_route]]
    # The same train boarded at the rider's other nearby stations. The search window runs
    # from when each station can be reached, so a later train can turn up only from a
    # farther station although it also calls at a nearer one. The planner keeps the
    # better variant of each train for the rider's preference.
    seen = {(h[0].trip, h[0].board, tuple((x.trip, x.alight) for x in h)) for h in out}
    for hops in list(out):
        h0 = hops[0]
        t = trips[h0.trip]
        for k in range(h0.alight):
            if k == h0.board or not t.is_call[k] or t.stops[k] not in ready:
                continue
            if t.dep[k] < ready[t.stops[k]] or not boardable(t, t.stops[k]):
                continue
            key = (h0.trip, k, tuple((x.trip, x.alight) for x in hops))
            if key in seen:
                continue
            seen.add(key)
            out.append([Hop(h0.trip, k, h0.alight)] + hops[1:])
    return out


@lru_cache(maxsize=1)
def covered_stations() -> frozenset[str]:
    """Stations the local timetable answers for: every National Rail station when the
    schedule store is loaded, and every stop of the Tube and DLR lines fetched."""
    out = set()
    if _load() is not None:
        out |= {"910G"}  # prefix marker, see covers()
    tube = _load_tube()
    if tube:
        out |= {st for j in tube["journeys"] for st, _ in j[6]}
    return frozenset(out)


def crs_of(stop_id: str) -> str | None:
    """The station's three-letter National Rail code, from the schedule's TIPLOC records."""
    data = _load()
    return (data or {}).get("crs", {}).get(stop_id)


def covers(stop_id: str) -> bool:
    c = covered_stations()
    return stop_id in c or ("910G" in c and stop_id.startswith("910G"))


def warm() -> None:
    """Load the store and resolve today and tomorrow (server start)."""
    try:
        if tube_stale():
            build_tube()
        today = datetime.now(LONDON).date()
        for d in (today, today + timedelta(days=1)):
            day(d)
    except Exception:  # noqa: BLE001  a missing or broken store falls back to TfL
        log.exception("timetable warm-up failed")
