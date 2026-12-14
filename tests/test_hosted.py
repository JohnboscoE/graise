import pytest

from graise import hosted

DAY = "2026-12-14"


def rows(**asked):
    return {r["name"]: r for r in hosted.desk({"date": DAY} | asked)["customers"]}


def test_the_sample_customers_show_every_standing():
    found = {name: (r["standing"], r["why"]) for name, r in rows().items()}
    assert found == {
        "Ines Valcourt": ("in_office", None),
        "Daniel Okonjo": ("unclear", "imprecise"),
        "Owen Pratt": ("unclear", "open"),
        "Tomas Reyhold": ("unclear", "open"),
        "Viktor Halden": ("unclear", "disputed"),
        "Amara Lindqvist": ("recent", None),
        "Pilar Sorensen": ("past", None),
    }


def test_a_visitors_marks_change_the_answer_and_only_for_that_customer():
    page = hosted.customer({"id": "person:owen-pratt", "date": DAY})
    assert len(page["to_mark"]) == 1  # the school is not listed again as his employer
    assert rows(no=page["to_mark"][0])["Owen Pratt"]["standing"] == "past"  # an older post has no mark, so it counts
    found = rows(no=",".join(p["id"] for p in page["posts"]))
    assert (found["Owen Pratt"]["standing"], found["Owen Pratt"]["why"]) == ("none", "not_public")
    assert found["Ines Valcourt"] == rows()["Ines Valcourt"]


def test_council_seats_and_employers_are_not_dropped():
    kinds = {p["value"]: p["kind"] for c in hosted._customers() for p in c["posts"]}
    assert kinds["Eastmere City Council"] == "MEMBER_OF" and kinds["Carvolt"] == "EMPLOYED_BY"


@pytest.mark.parametrize("asked", [{"id": "person:nobody", "date": DAY}, {"id": "person:owen-pratt", "date": "2026"}, {}])
def test_bad_requests_are_refused(asked):
    with pytest.raises(ValueError):
        hosted.customer(asked)
