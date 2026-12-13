import pytest

from graise import hosted


@pytest.mark.parametrize(
    "person, date, want",
    [
        ("Joan_Clos", "2007-04-12", "held"),
        ("Charles_B._Hoeven", "1965-06-10", "recent"),
        ("Pete_Wilson", "1971-03-01", "unclear"),
        ("Jos_Serrarens", "1916-05-01", "none"),
    ],
)
def test_saved_facts_give_the_demo_answers(person, date, want):
    assert hosted.check(f"/wiki/{person}", date)["verdict"] == want


@pytest.mark.parametrize("person, date", [("/wiki/Nobody", "2007-04-12"), ("/wiki/Joan_Clos", "2007"), ("/wiki/Joan_Clos", "")])
def test_bad_requests_are_refused(person, date):
    with pytest.raises(ValueError):
        hosted.check(person, date)
