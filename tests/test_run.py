import asyncio
import json

import pytest

from graise.answer import Answer, clean
from graise.load import Page, Question, sample_pages
from graise.run import run

QS = [Question(f"/wiki/{i}#P39#0", "?", ("Chair",), f"/wiki/{i}", "P39") for i in range(20)]


def test_none_means_abstain():
    assert clean(' "NONE." ') == ""
    assert clean("Nonesuch Press") == "Nonesuch Press"


def test_page_sample_is_fixed_and_grows():
    pages = {q.page_id: Page(q.page_id, (), "") for q in QS}
    small, large = sample_pages(QS, pages, 5), sample_pages(QS, pages, 9)
    assert small == sample_pages(QS, pages, 5)
    assert len(small[0]) == len(small[1]) == 5
    assert set(small[1]) < set(large[1])


def test_office_pages_are_added_to_the_same_random_sample():
    qs = [Question(f"/wiki/{i}#{'P39' if i % 4 == 0 else 'P54'}#0", "?", ("x",), f"/wiki/{i}", "P39" if i % 4 == 0 else "P54") for i in range(40)]
    pages = {q.page_id: Page(q.page_id, (), "") for q in qs}
    plain, more = sample_pages(qs, pages, 10)[0], sample_pages(qs, pages, 10, offices=3)[0]
    added = [q for q in more if q not in plain]
    assert len(more) == 13 and len(added) == 3 and {q.relation for q in added} == {"P39"}


def test_interrupted_run_continues_where_it_stopped(tmp_path):
    asked = []

    async def condition(q):
        asked.append(q.id)
        if len(asked) == 8:
            raise RuntimeError("network")
        return Answer("Chair", "ctx")

    out = tmp_path / "A.jsonl"
    with pytest.raises(ExceptionGroup):
        asyncio.run(run(condition, QS, "m", out, workers=1))
    predictions = asyncio.run(run(condition, QS, "m", out, workers=1))
    assert set(predictions) == {q.id for q in QS}
    rows = [json.loads(line) for line in out.open()]
    assert len(rows) == len({r["id"] for r in rows}) == 20
    with pytest.raises(SystemExit, match="holds answers from"):
        asyncio.run(run(condition, QS, "other", out, workers=1))
