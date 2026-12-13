import pytest

from graise.dates import interval
from graise.graph import Fact
from graise.verdict import status, verdict


def role(start, end, value="Minister"):
    low, high = interval(start, end)
    return Fact(value, "HELD_POSITION", value, start, end, low, high, "", "p")


@pytest.mark.parametrize(
    "start, end, day, expected",
    [
        ("2006-09-08", "2008-04-14", 20070412, "held"),
        ("2006-09-08", "2008-04-14", 20080414, "held"),  # the last day counts
        ("2006-09-08", "2008-04-14", 20060907, None),
        ("2006-09-08", "2008-04-14", 20090301, "recent"),
        ("2006-09-08", "2008-04-14", 20090415, None),  # a day past 12 months
        ("1997", "2006", 20000101, "held"),
        ("1997", "2006", 20060301, "unclear"),  # left some time in 2006
        ("1997", "2006", 19970301, "unclear"),
        ("1997", "2006", 20070601, "recent"),
        ("2011", "..", 20190101, "open"),
        ("2011", "..", 20110601, "unclear"),
        ("..", "1998", 19950101, "open"),
        ("..", "1998", 20050101, None),
    ],
)
def test_status(start, end, day, expected):
    assert status(role(start, end), day) == expected


def test_the_strongest_status_decides():
    roles = [role("2011", "..", "Trustee"), role("2014-03", "2018-06", "Treasurer"), role("1990", "1991", "Clerk")]
    best, found = verdict(roles, 20150701)
    assert best == "held"
    assert [(f.value, s) for f, s in found] == [("Treasurer", "held"), ("Trustee", "open")]
    assert verdict(roles, 19800101) == ("none", [])
