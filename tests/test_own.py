import asyncio

import pytest

from graise.config import RESULTS
from graise.dates import Fact, bound
from graise.graph import to_stints
from graise.ingest import extract
from graise.llm import LLM, Replies
from graise.load import Page
from graise.own import EXAMPLE, main, quote, run


def test_the_example_needs_no_key(tmp_path):
    path, name, date = EXAMPLE
    text = " ".join(path.read_text(encoding="utf-8").split())
    replies = Replies(tmp_path / "none.jsonl", [RESULTS / "example" / "replies.jsonl"])
    llm = LLM(model="qwen3.8-max", client=None, replies=replies)  # no client: asking the model would fail
    page = Page(name, (), text)
    _, columns = to_stints(asyncio.run(extract(page, llm, tmp_path)).facts, page)
    posts = {c["value"]: c for c in columns}
    minister = posts["Deputy Minister of Transport"]
    assert (minister["start"], minister["end"]) == ("2014-06", "2018-11-03")
    assert minister["low"] <= bound(date, upper=False) <= minister["high"]
    assert "2014" in minister["source"] and date[:4] not in text


def test_a_wrong_date_stops_before_anything_is_paid_for():
    for date in ("2015", "2015-13-01", "soon"):
        with pytest.raises(SystemExit, match="YYYY-MM-DD"):
            asyncio.run(run("text", "Name", date, None))


@pytest.mark.parametrize("args", [["--text", "a.txt"], ["--person", "Ann"], ["--text", "a.txt", "--person", "Ann"]])
def test_own_text_needs_all_three(monkeypatch, args):
    monkeypatch.setattr("sys.argv", ["own", *args])
    with pytest.raises(SystemExit, match="Give all three"):
        main()


def test_only_qwen_gets_qwens_setting():
    class Client:
        base_url = "https://example.test/v1"

    assert LLM(model="qwen3.8-max", client=Client())._reasoning_off() == {"enable_thinking": False}
    assert LLM(model="other", client=Client())._reasoning_off() == {}


def test_the_quote_gives_the_dates_or_says_it_does_not():
    first, second = "In 2012 Ann became Attorney General of Lowmoor.", "She returned as Attorney General in October 2019."
    fact = Fact("r", "HELD_POSITION", "Attorney General of Lowmoor", "2019-10", "..", 20191001, 99991231, first, "Ann")
    assert quote(fact, f"{first} {second}") == second
    assert "not its dates" in quote(fact, first)
