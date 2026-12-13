"""Partial dates as integers (YYYYMMDD) so that the graph database can compare them."""

import calendar
import re
from dataclasses import dataclass

MIN, MAX = 0, 99991231  # open start, open end
_DATE = re.compile(r"(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?$")


@dataclass(frozen=True)
class Fact:
    id: str
    relation: str
    value: str  # the object as the source words it
    start: str
    end: str
    low: int
    high: int
    source: str  # the sentence it comes from
    page: str


def bound(text: str, upper: bool) -> int | None:
    """The first or last day a partial date covers: 1997-05 is 19970501 or 19970531. None if it is not a date."""
    match = _DATE.match(text.strip())
    if not match:
        return None
    year, month, day = (int(g) if g else 0 for g in match.groups())
    if year == 0 or month > 12:
        return None
    month = month or (12 if upper else 1)
    last = calendar.monthrange(year, month)[1]
    return year * 10000 + month * 100 + (min(day, last) if day else last if upper else 1)


def interval(start: str, end: str) -> tuple[int, int] | None:
    """Bounds for a period; anything that is not a date is an open side. None if it has no date or runs backwards."""
    low, high = bound(start, upper=False), bound(end, upper=True)
    if low is None and high is None:
        return None
    low, high = MIN if low is None else low, MAX if high is None else high
    return (low, high) if low <= high else None
