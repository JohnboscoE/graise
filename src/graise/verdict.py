"""What the record supports about one date. Sources often give only a year, so "held" needs both sides to be certain."""

from .dates import bound
from .graph import Fact

# Regulation (EU) 2024/1624, Article 45: at least 12 months of enhanced due diligence after leaving office.
YEAR = 10000  # one year, in YYYYMMDD integers

# best first
STATUSES = (
    "held",  # began on or before the date and ended on or after it
    "unclear",  # the date falls in a year or month the source does not narrow down
    "open",  # began before the date, or ended after it, and the other side is not recorded
    "recent",  # ended in the 12 months before the date
)


def status(fact: Fact, day: int) -> str | None:
    """How a role stands on a day (YYYYMMDD). None if it neither covers the day nor ended in the 12 months before."""
    begin = bound(fact.start, upper=False), bound(fact.start, upper=True)  # first and last day it can have begun
    finish = bound(fact.end, upper=False), bound(fact.end, upper=True)
    if begin[0] and begin[0] > day:
        return None
    if finish[1] and finish[1] < day:
        return "recent" if finish[1] >= day - YEAR else None
    if (begin[1] and begin[1] > day) or (finish[0] and finish[0] < day):
        return "unclear"
    return "held" if begin[0] and finish[0] else "open"


def verdict(facts: list[Fact], day: int) -> tuple[str, list[tuple[Fact, str]]]:
    """The strongest status on the day, and every role that bears on it, strongest first."""
    found = [(f, s) for f in facts if (s := status(f, day))]
    found.sort(key=lambda pair: (STATUSES.index(pair[1]), -pair[0].low))
    return (found[0][1] if found else "none"), found
