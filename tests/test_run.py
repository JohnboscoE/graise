import asyncio
import json

import pytest

from graise.answer import Answer, clean
from graise.load import Question
from graise.run import run, sample

QS = [Question(f"/wiki/{i}#P39#0", "?", ("Chair",), f"/wiki/{i}", "P39") for i in range(20)]


def test_none_means_abstain():
    assert clean(' "NONE." ') == ""
    assert clean("Nonesuch Press") == "Nonesuch Press"


def test_sample_is_fixed():
    assert sample(QS, 5) == sample(QS, 5)
    assert len(sample(QS, 5)) == 5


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
