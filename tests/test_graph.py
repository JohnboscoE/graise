import asyncio

import pytest

from graise.dates import MAX, MIN, interval
from graise.graph import source_sentence, to_stints, plain_name
from graise.load import Page

TEXT = "Gibson was MP from 1997 to 2001 . He was again MP from 2005 to 2009 . He liked tea ."
PAGE = Page("/wiki/Ian_Gibson_(politician)", (("", TEXT),), TEXT)


def test_partial_dates_cover_their_whole_period():
    assert interval("1997-05", "2009") == (19970501, 20091231)
    assert interval("2004-02", "2004-02") == (20040201, 20040229)
    assert interval("1997", "..") == (19970101, MAX)
    assert interval("..", "2001-06-07") == (MIN, 20010607)


@pytest.mark.parametrize("period", [("..", ".."), ("2009", "1997"), ("soon", "later"), ("1997-13", "..")])
def test_periods_without_usable_dates_are_rejected(period):
    assert interval(*period) is None


def extract(relations):
    """Run SelfGraph's own extractor on a canned model reply."""
    from selfgraph import LLMExtractor
    from selfgraph.models import ParsedDocument

    class Canned:
        async def generate(self, *, system, user, output):
            return output.model_validate({"relations": relations})

    off = {k: {"enabled": False} for k in ("entities", "preferences", "decisions")}
    extractor = LLMExtractor(Canned(), llm_tasks=off, source_id=PAGE.id)
    return asyncio.run(extractor.extract(ParsedDocument(text=TEXT, media_type="text/plain", metadata={})))


def rel(to, periods, kind="HELD_POSITION", subject="SUBJECT"):
    return {"from_entity": subject, "type": kind, "to_entity": to, "properties": periods}


def test_two_spells_in_one_role_survive_selfgraphs_merge():
    out, columns = to_stints(extract([rel("MP", {"1997/2001": "MP"}), rel("MP", {"2005/2009": "MP"})]), PAGE)
    assert [(c["low"], c["high"]) for c in columns] == [(19970101, 20011231), (20050101, 20091231)]
    assert len({r.id for r in out.relations}) == 2
    assert columns[1]["source"] == "He was again MP from 2005 to 2009 ."
    assert all(r.evidence for r in out.relations)


def test_long_wording_is_kept_in_full():
    long = "Member of Parliament ( MP ) for Norwich North"
    _, columns = to_stints(extract([rel("MP for Norwich North", {"1997/..": long})]), PAGE)
    assert columns[0]["value"] == long


def test_subject_gets_the_page_name_and_others_are_ignored():
    out, columns = to_stints(
        extract([rel("MP", {"1997/2001": "MP"}), rel("Tea", {"1997/2001": "tea"}, subject="Bob"), rel("X", {"../..": "X"})]),
        PAGE,
    )
    assert len(columns) == 1
    assert {(e.type, e.name) for e in out.entities} == {("Person", "Ian Gibson (politician)"), ("Position", "MP")}


def test_render_says_the_dates_are_checked_and_shows_a_source_once():
    from graise.graph import Fact
    from graise.query import Lookup, best_first, render

    found = [
        Fact("1", "HELD_POSITION", "MP", "1997", "2001", 19970101, 20011231, "He was MP , then chair .", "p"),
        Fact("2", "HELD_POSITION", "Chair", "2001", "..", 20010101, MAX, "He was MP , then chair .", "p"),
    ]
    asked = Lookup(subject="Gibson", types=[], start="2001", end="2001")
    text = render("Gibson", best_first(found, None), asked)
    assert "already checked" in text and "already checked" not in render("Gibson", found, None)
    assert text.index("Chair | 2001 to not recorded") < text.index("MP | 1997 to 2001")
    assert text.count("He was MP , then chair .") == 1
    after_1999, after_2005 = (best_first(found, interval(year, "..")) for year in ("1999", "2005"))
    assert [f.value for f in after_1999] == ["MP", "Chair"]
    assert [f.value for f in after_2005] == ["Chair", "MP"]


def test_subject_written_by_name_is_still_the_subject():
    _, columns = to_stints(extract([rel("MP", {"1997/2001": "MP"}, subject="Ian Gibson")]), PAGE)
    assert len(columns) == 1


@pytest.mark.parametrize(
    "value, stored",
    [("Patrol Squadron 11 ( VP-11 )", "Patrol Squadron 11"), ("Seimas member (Democratic Labour Party)",) * 2, ("( NAA )",) * 2,
     ("29th mayor of San Diego", "mayor of San Diego"), ("4th Infantry Division",) * 2],
)
def test_plain_name(value, stored):
    assert plain_name(value) == stored


def test_source_sentence_is_empty_when_the_wording_is_not_in_the_text():
    assert source_sentence(TEXT, "Chair", "1997", "2001") == ""
