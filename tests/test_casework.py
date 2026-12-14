import pytest

from graise.casework import customer_list, customer_page, disagree, review, same_post
from graise.dates import Fact, interval

DAY = "2026-12-14"


def post(start, end, value="Minister of Energy", doc="a", id=None):
    low, high = interval(start, end)
    return Fact(id or f"{value}|{doc}|{start}", "HELD_POSITION", value, start, end, low, high, "", doc)


@pytest.mark.parametrize(
    "start, end, standing, why",
    [
        ("2024-02-01", "2028-01-31", "in_office", None),
        ("2024-03-04", "..", "unclear", "open"),  # nothing says the person is still in office, or has left
        ("2020", "2026", "unclear", "imprecise"),
        ("2020", "2026-06-30", "recent", None),
        ("2008", "2015", "past", None),
        ("2027-01", "2030", "none", None),  # has not begun
    ],
)
def test_one_post_gives_the_customers_standing(start, end, standing, why):
    found = review([post(start, end)], {}, DAY)
    assert (found["standing"], found["why"]) == (standing, why)


def test_no_posts_is_not_the_same_as_none_that_count():
    assert review([], {}, DAY)["why"] is None
    school = post("2017", "..", "Head teacher")
    assert review([school], {}, DAY)["standing"] == "unclear"
    found = review([school], {school.id: False}, DAY)
    assert (found["standing"], found["why"], found["to_mark"]) == ("none", "not_public", [])


def test_someone_who_left_is_shown_with_the_post_they_left_last():
    council, mayor = post("2003", "2008", "Councillor"), post("2008", "2015", "Mayor")
    assert review([council, mayor], {}, DAY)["rests_on"][0] == mayor.id


def test_only_posts_that_bear_on_the_day_need_a_mark():
    now, old = post("2024", "2028", "Senator"), post("2001", "2004", "Clerk")
    assert review([now, old], {}, DAY)["to_mark"] == [now.id]
    assert review([now, old], {now.id: True}, DAY)["to_mark"] == []


def test_extra_checks_run_twelve_months_past_the_last_day_the_post_can_have_ended():
    assert review([post("2020", "2026-06-30")], {}, DAY)["until"] == "2027-06-30"
    assert review([post("2020", "2025")], {}, DAY)["until"] == "2026-12-31"  # only a year: take its last day
    assert review([post("2020", "2024-02-29")], {}, DAY)["until"] == "2025-03-01"  # no 29 February in 2025
    assert review([post("2020", "..")], {}, DAY)["until"] is None
    both = [post("2020", "2026-06-30"), post("2021", "2026-09-30", "Head teacher", id="school")]
    assert review(both, {"school": False}, DAY)["until"] == "2027-06-30"


def test_two_documents_that_disagree_make_the_standing_unclear():
    # by one document the 12 months are over, by the other they are not
    a, b = post("2019-05", "2025-11-28"), post("2019-05", "2026-02", doc="b")
    found = review([a, b], {}, DAY)
    assert (found["standing"], found["why"]) == ("unclear", "disputed")
    assert found["disputes"] == [[a.id, b.id]]
    assert found["until"] == "2027-02-28"  # the later of the two
    # marked as not the same thing to count, the dispute goes away
    assert review([a, b], {b.id: False}, DAY)["standing"] == "past"


def test_a_disagreement_that_does_not_matter_on_the_day_is_shown_but_changes_nothing():
    a, b = post("2001", "2004"), post("2001", "2006", doc="b")
    found = review([a, b], {}, DAY)
    assert found["standing"] == "past" and found["disputes"]


def test_a_second_document_can_supply_the_missing_end():
    a, b = post("2019", ".."), post("2019-05", "2022-03-01", doc="b")
    assert review([a], {}, DAY)["standing"] == "unclear"
    found = review([a, b], {}, DAY)
    assert (found["standing"], found["until"], found["disputes"]) == ("past", "2023-03-01", [])


@pytest.mark.parametrize(
    "a, b, same",
    [
        ("Deputy Minister of Transport", "deputy transport minister", True),
        ("State Secretary for Infrastructure", "State Secretary for Infrastructure of Norland", True),
        ("Minister of Transport", "Deputy Minister of Transport", False),
        ("Mayor", "Mayor of Eastmere", False),  # one shared word is too little
        ("Senator", "senator", True),
    ],
)
def test_same_post(a, b, same):
    assert same_post(a, b) is same_post(b, a) is same


def test_more_detail_and_a_second_spell_are_not_disagreements():
    assert not disagree(post("2019", "2025"), post("2019-05-02", "2025-11-28", doc="b"))
    assert not disagree(post("2009", "2013"), post("2013", "2018", doc="b"))  # one spell after the other
    assert not disagree(post("2009", "2011"), post("2013", "2018", doc="b"))
    assert not disagree(post("2009", "2013"), post("2009", "2014"))  # the same document
    assert disagree(post("2009", "2013"), post("2010", "2013", doc="b"))


def customer(name, *posts, documents=("a",)):
    rows = [
        {"id": p.id, "kind": p.relation, "value": p.value, "start": p.start, "end": p.end, "low": p.low, "high": p.high}
        | {"quote": "", "dated": True, "document": p.page}
        for p in posts
    ]
    return {"id": name, "name": name, "sample": False, "documents": [{"id": d} for d in documents], "posts": rows}


def test_a_decision_goes_stale_with_the_documents_and_marks_but_not_with_the_day():
    a = post("2020", "2026-06-30")
    page = customer_page(customer("Ann", a), {}, DAY)
    assert customer_page(customer("Ann", a), {}, "2030-01-01")["fingerprint"] == page["fingerprint"]
    marked = customer_page(customer("Ann", a), {a.id: True}, DAY)
    more = customer_page(customer("Ann", a, documents=("a", "b")), {}, DAY)
    assert len({p["fingerprint"] for p in (page, marked, more)}) == 3
    assert marked["posts"][0]["counts"] is True and page["posts"][0]["counts"] is None


def test_the_list_puts_those_who_may_need_checks_first():
    pages = [
        customer_page(customer(name, *posts), {}, DAY)
        for name, posts in {"None": [], "Past": [post("2001", "2004")], "Now": [post("2024", "2028")]}.items()
    ]
    rows = customer_list(pages)
    assert [r["name"] for r in rows] == ["Now", "Past", "None"]
    assert rows[0]["post"] == {"kind": "HELD_POSITION", "value": "Minister of Energy", "start": "2024", "end": "2028"} and rows[2]["post"] is None


@pytest.mark.parametrize("date", ["2026", "2026-02-31", "", "soon"])
def test_a_date_that_is_not_a_day_is_refused(date):
    with pytest.raises(ValueError):
        review([], {}, date)


def test_the_list_shows_the_post_whose_dates_decided():
    """A post without an end can borrow its standing from a document that gives one. The list then shows that one."""
    for end, standing in [("2015", "past"), ("2026-06-30", "recent"), ("2028", "in_office")]:
        open_ended, full = post("2010", ".."), post("2010", end, doc="b")
        row = customer_list([customer_page(customer("Ann", open_ended, full, documents=("a", "b")), {}, DAY)])[0]
        assert (row["standing"], row["post"]["end"]) == (standing, end)
