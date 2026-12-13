import json

import pytest

from graise.load import Question
from graise.report import build, effort, markdown, percentile, same_answers, site

QS = [
    Question("/wiki/A#P39#0", "Who was A in 1999?", ("Chair",), "/wiki/A", "P39"),
    Question("/wiki/A#P39#1", "Who was A in 1899?", ("",), "/wiki/A", "P39"),
    Question("/wiki/B#P54#0", "Where did B play in 2001?", ("Leeds",), "/wiki/B", "P54"),
    Question("/wiki/B#P54#1", "Where did B play in 2005?", ("York",), "/wiki/B", "P54"),
]


def rows(*predictions, em, cost, context=""):
    return {
        q.id: {"prediction": p, "em": e, "cost": cost, "seconds": i + 1.0, "retrieval_seconds": 0.01, "tokens_in": 100}
        | {"tokens_out": 10, "context": context, "trace": {"lookup": {"subject": q.page_id}}}
        for i, (q, p, e) in enumerate(zip(QS, predictions, em))
    }


RUNS = {
    "A": rows("Clerk", "", "Leeds", "York", em=[0, 1, 1, 1], cost=0.001),
    "D": rows("Chair", "", "Leeds", "", em=[1, 1, 1, 0], cost=0.002, context="A:\n- held position: Chair | 1998 to 2001 | A chaired."),
}
INGEST = {"facts": 7, "failed_chunks": 0, "usage": {"calls": 2, "cost": 0.04}}
META = {"split": "dev", "pages": 1, "office_pages_added": 1, "date": "2026-12-13", "commit": "abc", "uncommitted_code": False, "model": "m"} | {
    "usd_per_million_tokens": None,
    "replies": {"saved_earlier": 8, "asked_now": 0},
    "embedder": "e",
    "passages": 5,
    "workers": 1,
    "data_sha256": {},
}


def test_percentiles_are_measured_times():
    assert percentile([3, 1, 2, 4], 0.5) == 2
    assert percentile(list(range(1, 101)), 0.95) == 95
    assert percentile([7], 0.95) == 7


def test_only_graise_pays_for_the_graph():
    s = build(QS, RUNS, INGEST, META)
    a, d = (s["conditions"][c]["effort"] for c in "AD")
    assert a["graph_cost"] == 0 and d["graph_cost"] == pytest.approx(0.01)
    assert effort(list(RUNS["A"].values()))["seconds_p50"] == 2


def test_the_report_says_who_won_what_and_that_this_is_practice():
    s = build(QS, RUNS, INGEST, META)
    assert s["compared"]["D-A"]["all"]["better"] == s["compared"]["D-A"]["all"]["worse"] == 1
    text = markdown(s, QS, RUNS)
    assert "1 drawn at random, plus 1 drawn at random from the other pages about political offices" in text
    assert "practice questions" in text and "This is the final test" not in text
    assert "**Only Graise was right.** Who was A in 1999?" in text
    assert "**Only vector RAG was right.** Where did B play in 2005?" in text
    assert site(s)["rows"][0] == {"name": "Exact match", "rag": "75.0%", "graise": "75.0%"}


def test_a_missing_answer_stops_the_report():
    short = {"A": dict(list(RUNS["A"].items())[:3])}
    with pytest.raises((ValueError, KeyError)):
        build(QS, short, INGEST, META)


def test_a_rerun_is_compared_answer_by_answer(tmp_path):
    published = [{"id": key, "prediction": row["prediction"]} for key, row in RUNS["A"].items()]
    published[0]["prediction"] = "Other"
    (tmp_path / "A.jsonl").write_text("\n".join(map(json.dumps, published)) + "\n", encoding="utf-8")
    assert same_answers(RUNS, tmp_path) == [f"Vector RAG: 3 of 4 answers are the same as in {tmp_path.name}/A.jsonl"]
