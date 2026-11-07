"""Day-type classification for rule windows (Europe/London local time)."""

from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from .http import get_json

LONDON = ZoneInfo("Europe/London")
BANK_HOLIDAYS_URL = "https://www.gov.uk/bank-holidays.json"


@lru_cache(maxsize=1)
def bank_holidays() -> tuple[frozenset[date], dict]:
    body, meta = get_json(BANK_HOLIDAYS_URL)
    events = body["england-and-wales"]["events"]  # type: ignore[index]
    return frozenset(date.fromisoformat(e["date"]) for e in events), meta


def is_restricted_day(when: datetime) -> bool:
    """True on Monday-Friday that is not an England & Wales public holiday.

    Every rule encoded in the spike uses this definition ("Monday to Friday,
    except public holidays" / "weekends and bank holidays: anytime").
    """
    local = when.astimezone(LONDON).date()
    holidays, _ = bank_holidays()
    return local.weekday() < 5 and local not in holidays


def day_label(when: datetime) -> str:
    local = when.astimezone(LONDON).date()
    holidays, _ = bank_holidays()
    if local in holidays:
        return "public holiday"
    return "weekday" if local.weekday() < 5 else "weekend"
