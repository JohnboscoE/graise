"""What a customer's posts mean for a screening decision on one day. Standard library only: the online copy runs it too.

Each post is a fact with the dates its document gives. The analyst marks which posts count as public office; a post
without a mark counts, so nothing drops out of the check unseen."""

import datetime
import hashlib
import json
import re

from .dates import Fact, bound
from .verdict import YEAR, status

OPEN = ".."
# A customer's standing, strongest first, from the standing of the posts.
BEARING = ("held", "disputed", "unclear", "open", "recent")
STANDING = {"held": "in_office", "recent": "recent", "past": "past"}
WHY = {"disputed": "disputed", "unclear": "imprecise", "open": "open"}
# The order of the customer list: what may need extra checks comes first.
ORDER = ("in_office", "unclear", "recent", "past", "none")

SMALL = {"of", "the", "for", "and", "in", "a", "an", "to", "at"}
RANK = set("deputy vice assistant acting interim shadow junior under associate parliamentary honorary candidate".split())


def _words(value: str) -> set[str]:
    return set(re.findall(r"\w+", value.lower())) - SMALL


def same_post(a: str, b: str) -> bool:
    """Whether two wordings look like one post. One may say more, but a deputy minister is not the minister."""
    short, long = sorted((_words(a), _words(b)), key=len)
    return bool(short) and (short == long or (len(short) > 1 and short < long and not (long - short) & RANK))


def _agree(a: str, b: str) -> bool:
    """Whether two partial dates can be the same day. A date that is not given contradicts nothing."""
    if OPEN in (a, b):
        return True
    return bound(a, False) <= bound(b, True) and bound(b, False) <= bound(a, True)


def disagree(a: Fact, b: Fact) -> bool:
    """Whether two documents give different dates for one spell in what looks like the same post."""
    if a.page == b.page or not same_post(a.value, b.value) or a.low > b.high or b.low > a.high:
        return False
    starts, ends = _agree(a.start, b.start), _agree(a.end, b.end)
    if starts or ends:
        return not (starts and ends)
    # both sides differ: two spells in a row share at most the date where one ends and the other begins
    in_a_row = any(OPEN not in (x.end, y.start) and _agree(x.end, y.start) for x, y in ((a, b), (b, a)))
    return not in_a_row


def _completes(fact: Fact, other: Fact) -> bool:
    """Whether the other fact has a date this one lacks, for the same spell."""
    return (
        (fact.start == OPEN != other.start or fact.end == OPEN != other.end)
        and not (other.start == OPEN != fact.start or other.end == OPEN != fact.end)
        and same_post(fact.value, other.value)
        and _agree(fact.start, other.start)
        and _agree(fact.end, other.end)
        and fact.low <= other.high
        and other.low <= fact.high
    )


def _standing(fact: Fact, day: int) -> str | None:
    """How one post stands on the day. None if it begins later."""
    found = status(fact, day)
    if found:
        return found
    begin = bound(fact.start, upper=False)
    return None if begin and begin > day else "past"


def _year_after(day: int) -> str:
    year, month, date = day // 10000 + 1, day // 100 % 100, day % 100
    if (month, date) == (2, 29):  # the day after 28 February, so that the 12 months are never short
        month, date = 3, 1
    return datetime.date(year, month, date).isoformat()


def day_of(date: str) -> int:
    day = bound(date, upper=False)
    if not day or len(date) != 10:
        raise ValueError("The date must be a day, written YYYY-MM-DD.")
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise ValueError("That day does not exist.") from None
    return day


def review(posts: list[Fact], marks: dict[str, bool], date: str) -> dict:
    """The customer's standing on a day, what it rests on, and what the analyst still has to look at."""
    day = day_of(date)
    counted = [p for p in posts if marks.get(p.id) is not False]
    own = {p.id: _standing(p, day) for p in posts}
    standings = dict(own)
    completed = {p.id for p in posts if any(_completes(p, q) for q in counted)}
    for p in posts:
        if fuller := [own[q.id] for q in counted if _completes(p, q)]:
            standings[p.id] = min(fuller, key=[*BEARING, "past", None].index)
    disputes = [(a, b) for i, a in enumerate(counted) for b in counted[i + 1 :] if disagree(a, b)]
    clash = {p.id for a, b in disputes if standings[a.id] != standings[b.id] for p in (a, b)}
    standings |= {id: "disputed" for id in clash}

    ranked = [s for s in (*BEARING, "past") if any(standings[p.id] == s for p in counted)]
    best = ranked[0] if ranked else None
    bearing = [p for p in posts if standings[p.id] in BEARING]
    standing = STANDING.get(best, "unclear" if best else "none")
    why = WHY.get(best) or ("not_public" if best is None and any(standings.values()) else None)

    until = None
    started = [p for p in counted if standings[p.id] and p.id not in completed]
    if started and all(p.end != OPEN for p in started):
        until = _year_after(max(bound(p.end, upper=True) for p in started))
    return {
        "standing": standing,
        "why": why,
        "until": until,
        "standings": standings,
        # the posts the standing rests on: first those with dates of their own, the one that ended last in front
        "rests_on": [
            p.id for p in sorted(counted, key=lambda p: (p.id in completed, -p.high)) if best and standings[p.id] == best
        ],
        "to_mark": [p.id for p in bearing if p.id not in marks],
        "disputes": [[a.id, b.id] for a, b in disputes],
    }


def customer_page(customer: dict, marks: dict[str, bool], date: str) -> dict:
    """Everything the analyst sees about one customer, as of a day. The marks are this customer's only."""
    facts = [
        Fact(p["id"], p["kind"], p["value"], p["start"], p["end"], p["low"], p["high"], p["quote"], p["document"])
        for p in customer["posts"]
    ]
    found = review(facts, marks, date)
    standings = found.pop("standings")
    posts = [p | {"standing": standings[p["id"]], "counts": marks.get(p["id"])} for p in customer["posts"]]
    # It changes with the documents and the marks but not with the day, so it tells when a decision is out of date.
    basis = json.dumps([sorted(d["id"] for d in customer["documents"]), sorted(marks.items())])
    fingerprint = hashlib.sha256(basis.encode()).hexdigest()[:16]
    return customer | found | {"posts": posts, "date": date, "fingerprint": fingerprint}


def list_row(page: dict) -> dict:
    """The same customer as one line of the list."""
    top = next((p for p in page["posts"] if p["id"] in page["rests_on"][:1]), None)
    return {k: page[k] for k in ("id", "name", "sample", "standing", "why", "until", "fingerprint")} | {
        "post": top and {k: top[k] for k in ("kind", "value", "start", "end")},
        "posts": [{k: p[k] for k in ("id", "start", "end", "standing", "counts")} for p in page["posts"]],
        "to_mark": len(page["to_mark"]),
        "disputes": len(page["disputes"]),
    }


def customer_list(pages: list[dict]) -> list[dict]:
    """The list, with those who may need extra checks first."""
    return sorted(map(list_row, pages), key=lambda r: (ORDER.index(r["standing"]), r["name"]))
