import pytest

from graise.load import Question
from graise.score import bootstrap_mean, compare, score_one, summarize


def q(n, targets, page="/wiki/A", relation="P39"):
    return Question(f"{page}#{relation}#{n}", "?", tuple(targets), page, relation)


def test_official_scorer_takes_the_best_of_several_golds():
    assert score_one(q(0, ["Chair", "Member of Parliament"]), "the member of parliament") == (1, 1)


def test_empty_answer_is_right_only_when_unanswerable():
    assert score_one(q(0, [""]), "") == (1, 1)
    assert score_one(q(0, ["Chair"]), "")[0] == 0
    assert score_one(q(0, [""]), "Chair")[0] == 0


def test_summary_slices_and_abstention():
    qs = [q(0, ["Chair"]), q(1, [""]), q(0, [""], "/wiki/B", "P54"), q(1, ["Leeds"], "/wiki/B", "P54")]
    s = summarize(qs, dict(zip([x.id for x in qs], ["Chair", "", "Leeds", ""])))
    assert s["all"]["em"] == 0.5
    assert s["all"]["abstain_precision"] == 0.5
    assert s["all"]["abstain_recall"] == 0.5
    assert s["pep"]["em"] == 1 and s["other"]["em"] == 0


def test_missing_prediction_is_an_error():
    with pytest.raises(ValueError, match="no prediction"):
        summarize([q(0, ["Chair"])], {})


def test_paired_comparison_and_interval():
    qs = [q(i, ["Chair"], f"/wiki/{i}") for i in range(10)]
    c = compare(qs, {x.id: "Chair" for x in qs}, {x.id: "Clerk" for x in qs})
    assert c == {"n": 10, "em_diff": 1, "em_diff_ci": [1, 1], "f1_diff": 1, "f1_diff_ci": [1, 1], "better": 10, "worse": 0}
    low, high = bootstrap_mean({"a": 0.0, "b": 1.0}, {"a": "x", "b": "y"})
    assert (low, high) == (0, 1)
