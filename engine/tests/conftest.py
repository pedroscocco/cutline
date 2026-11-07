from datetime import date, datetime

import pytest

from cutline import calendar
from cutline.calendar import LONDON
from cutline.eligibility import Evaluator
from cutline.model import Provenance, Stop, TransitLeg

# Approximate coordinates for stations used by fixtures (only direction
# inference needs them; identity is always the NaPTAN id).
S = {
    "910GLIVST": ("London Liverpool Street", 51.5178, -0.0817),
    "910GLIVSTLL": ("Liverpool Street (Elizabeth)", 51.5178, -0.0817),
    "910GBTHNLGR": ("Bethnal Green", 51.5240, -0.0597),
    "910GHAKNYNM": ("Hackney Downs", 51.5490, -0.0606),
    "910GCLAPTON": ("Clapton", 51.5617, -0.0569),
    "910GSTJMSST": ("St James Street", 51.5810, -0.0329),
    "910GWLTWCEN": ("Walthamstow Central", 51.5830, -0.0199),
    "910GPADTON": ("London Paddington", 51.5154, -0.1755),
    "910GPADTLL": ("Paddington (Elizabeth)", 51.5154, -0.1755),
    "910GACTONML": ("Acton Main Line", 51.5172, -0.2668),
    "910GEALINGB": ("Ealing Broadway", 51.5150, -0.3017),
    "910GHGHI": ("Highbury & Islington", 51.5459, -0.1048),
    "910GCNNB": ("Canonbury", 51.5487, -0.0922),
    "910GDALSKLD": ("Dalston Kingsland", 51.5481, -0.0757),
    "910GHACKNYC": ("Hackney Central", 51.5472, -0.0562),
    "940GZZDLGRE": ("Greenwich DLR", 51.4781, -0.0149),
    "940GZZDLCUT": ("Cutty Sark DLR", 51.4818, -0.0104),
    "940GZZDLSHA": ("Shadwell DLR", 51.5117, -0.0567),
    "940GZZDLBNK": ("Bank DLR", 51.5133, -0.0886),
    "940GZZDLTWG": ("Tower Gateway DLR", 51.5106, -0.0743),
    "940GZZLUSTD": ("Stratford LU", 51.5419, -0.0033),
    "940GZZLUWHM": ("West Ham LU", 51.5287, 0.0056),
    "940GZZLUCGT": ("Canning Town LU", 51.5139, 0.0083),
    "940GZZLUNGW": ("North Greenwich LU", 51.5005, 0.0039),
    "940GZZLUWSM": ("Westminster LU", 51.5010, -0.1254),
    "940GZZLUFYR": ("Finchley Road LU", 51.5472, -0.1803),
    "940GZZLUWHP": ("West Hampstead LU", 51.5469, -0.1906),
    "940GZZLUKBN": ("Kilburn LU", 51.5471, -0.2047),
    "940GZZLUBST": ("Baker Street LU", 51.5226, -0.1571),
    "940GZZLUPAC": ("Paddington LU", 51.5154, -0.1755),
    "940GZZLUWKA": ("Warwick Avenue LU", 51.5235, -0.1835),
    "910GSTALBCY": ("St Albans City", 51.7504, -0.3275),
    "910GKNTSHTN": ("Kentish Town", 51.5502, -0.1404),
    "910GSTPXBOX": ("St Pancras International LL", 51.5310, -0.1260),
    "910GSTPX": ("St Pancras International", 51.5310, -0.1260),
    "910GFRNDNLT": ("Farringdon", 51.5203, -0.1053),
    "910GCTMSLNK": ("City Thameslink", 51.5139, -0.1036),
    "910GBLFR": ("Blackfriars", 51.5115, -0.1034),
    "910GLNDNBDC": ("London Bridge", 51.5050, -0.0860),
    "910GHERNEH": ("Herne Hill", 51.4533, -0.1020),
    "910GMLHB": ("Mill Hill Broadway", 51.6132, -0.2493),
    "910GHDON": ("Hendon", 51.5800, -0.2386),
    "910GBEDFDM": ("Bedford", 52.1362, -0.4797),
    "910GFLITWCK": ("Flitwick", 52.0036, -0.4952),
    "910GLUTOAPY": ("Luton Airport Parkway", 51.8724, -0.3959),
    "910GDRYP": ("Drayton Park", 51.5527, -0.1055),
    "910GESSEXRD": ("Essex Road", 51.5407, -0.0963),
    "910GOLDST": ("Old Street", 51.5257, -0.0883),
    "910GMRGT": ("Moorgate", 51.5186, -0.0886),
    "910GKNGX": ("London King's Cross", 51.5308, -0.1238),
    "910GFNPK": ("Finsbury Park", 51.5643, -0.1065),
    "910GHRGY": ("Harringay", 51.5772, -0.1050),
    "910GRDNGSTN": ("Reading", 51.4589, -0.9718),
    "910GLEWISHM": ("Lewisham", 51.4657, -0.0142),
    "910GBLKHTH": ("Blackheath", 51.4660, 0.0090),
}


def stop(i: str) -> Stop:
    n, lat, lon = S[i]
    return Stop(i, n, lat, lon)


MILDMAY = ["910GHGHI", "910GCNNB", "910GDALSKLD", "910GHACKNYC"]


def leg(mode, line, ids, dep, arr, day="2026-11-04") -> TransitLeg:
    """Build a fixture leg. dep/arr are HH:MM[:SS] on ``day`` (Europe/London)."""
    d = date.fromisoformat(day)
    t = lambda s: datetime.combine(d, datetime.strptime(s, "%H:%M:%S" if s.count(":") == 2 else "%H:%M").time(), LONDON)
    stops = [stop(i) for i in ids]
    return TransitLeg(mode, line, line.title(), "", stops[0], stops[-1], stops, t(dep), t(arr), None,
                      Provenance("fixture", "2026-11-02"))


@pytest.fixture(autouse=True)
def fixed_holidays(monkeypatch):
    hols = frozenset({date(2026, 8, 31), date(2026, 12, 25), date(2026, 12, 28)})
    monkeypatch.setattr(calendar, "bank_holidays", lambda: (hols, {"url": "fixture"}))


@pytest.fixture
def ev() -> Evaluator:
    return Evaluator(coords=lambda i: (S[i][1], S[i][2]) if i in S else None)
