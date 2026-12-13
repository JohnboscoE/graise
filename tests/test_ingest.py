import asyncio

import pytest

from graise.ingest import extract
from graise.llm import BudgetExceeded, Usage
from graise.load import Page

TEXT = "Gibson was MP from 1997 to 2001 ."
PAGE = Page("/wiki/Ian_Gibson", (("", TEXT),), TEXT)
REPLY = {"relations": [{"from_entity": "SUBJECT", "type": "HELD_POSITION", "to_entity": "MP", "properties": {"1997/2001": "MP"}}]}


class Fake:
    concurrency = 2

    def __init__(self, error=None):
        self.error, self.calls, self.usage = error, [], Usage(cost=0.5)

    def fork(self):
        return self

    async def generate(self, *, system, user, output):
        self.calls.append(user)
        if self.error:
            raise self.error
        return output.model_validate(REPLY)


def test_a_page_is_paid_for_once(tmp_path):
    llm = Fake()
    first = asyncio.run(extract(PAGE, llm, tmp_path))
    again = asyncio.run(extract(PAGE, llm, tmp_path))
    assert len(llm.calls) == 1  # relations only, and nothing the second time
    assert "Page: Ian Gibson" in llm.calls[0] and TEXT in llm.calls[0]
    assert again.facts == first.facts and again.usage.cost == 0.5


def test_hitting_the_spending_cap_stops_the_run_and_saves_nothing(tmp_path):
    with pytest.raises(BudgetExceeded):
        asyncio.run(extract(PAGE, Fake(BudgetExceeded("limit")), tmp_path))
    assert not list(tmp_path.iterdir())
