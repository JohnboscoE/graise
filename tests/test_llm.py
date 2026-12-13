import asyncio
from types import SimpleNamespace as NS

import pytest
from pydantic import BaseModel

from graise.llm import LLM, BudgetExceeded, Ledger, NoKey, Replies


class Out(BaseModel):
    year: int


def fake(canned, **kwargs):
    """An LLM whose endpoint returns the given (text, finish_reason) canned in turn."""
    sent = []

    async def create(**params):
        sent.append(params)
        text, finish = canned[len(sent) - 1]
        usage = NS(prompt_tokens=1000, completion_tokens=10)
        return NS(choices=[NS(finish_reason=finish, message=NS(content=text))], usage=usage)

    client = NS(base_url="https://example.test/v1", chat=NS(completions=NS(create=create)))
    return LLM("m", client, **({"prices": (1.0, 2.0)} | kwargs)), sent


def test_rejected_output_is_retried_and_still_counted():
    llm, sent = fake([('{"year": "soon"}', "stop"), ('```json\n{"year": 1997}\n```', "stop")])
    out, used = asyncio.run(llm.parse("s", "u", Out))
    assert out.year == 1997
    assert (used.calls, used.tokens_in) == (2, 2000)
    assert llm.usage.cost == pytest.approx(2 * 0.00102)
    assert all(p["temperature"] == 0 for p in sent)


def test_truncated_reply_is_an_error_but_its_cost_counts():
    llm, _ = fake([("{", "length")])
    with pytest.raises(ValueError, match="cut off"):
        asyncio.run(llm.complete("s", "u"))
    assert llm.usage.calls == 1


def test_unknown_cost_is_an_error_not_zero():
    llm, _ = fake([("x", "stop")], prices=None)
    with pytest.raises(RuntimeError, match="LLM_PRICES"):
        asyncio.run(llm.complete("s", "u"))


def test_spending_cap_holds_across_runs(tmp_path):
    path = tmp_path / "spend.tsv"
    llm, sent = fake([("x", "stop")] * 5, ledger=Ledger(path, 0.002))
    asyncio.run(llm.complete("s", "u"))
    asyncio.run(llm.complete("s", "u"))
    again, sent_again = fake([("x", "stop")], ledger=Ledger(path, 0.002))
    with pytest.raises(BudgetExceeded):
        asyncio.run(again.complete("s", "u"))
    assert len(sent) == 2 and not sent_again


def test_a_saved_reply_is_not_paid_for_again_but_still_counted(tmp_path):
    path = tmp_path / "replies.jsonl"
    llm, sent = fake([("x", "stop")], replies=Replies(path))
    first = asyncio.run(llm.complete("s", "u"))
    again, sent_again = fake([("y", "stop")], replies=Replies(path), ledger=Ledger(tmp_path / "spend.tsv", 0.001))
    assert asyncio.run(again.complete("s", "u")) == first
    assert len(sent) == 1 and not sent_again
    assert again.usage.cost == llm.usage.cost and again.ledger.spent == 0


def test_published_replies_work_without_a_key_and_nothing_else_does(tmp_path):
    published = tmp_path / "published.jsonl"
    llm, _ = fake([("x", "stop")], replies=Replies(published))
    paid = asyncio.run(llm.complete("s", "u"))
    replies = Replies(tmp_path / "own.jsonl", [published, tmp_path / "missing.jsonl"])
    judge = LLM("m", None, replies=replies)
    assert asyncio.run(judge.complete("s", "u")) == paid
    assert (len(replies.used), replies.new) == (1, 0)
    with pytest.raises(NoKey, match="make report"):
        asyncio.run(judge.complete("s", "another question"))
