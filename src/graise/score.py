"""Scoring with TimeQA's own utils.py, plus slices, abstention and confidence intervals."""

import importlib.util
import random
from collections import defaultdict
from functools import lru_cache

from .config import DATA
from .load import Question

DRAWS = 2000
SEED = 13


@lru_cache
def official():
    """The benchmark's utils.py, loaded unchanged (its hash is checked by `make data`)."""
    spec = importlib.util.spec_from_file_location("timeqa_utils", DATA / "utils.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score_one(question: Question, prediction: str) -> tuple[float, float]:
    """Official exact match and F1 for one question, each 0 to 1."""
    raw = official().get_raw_scores({question.id: prediction}, {question.id: list(question.targets)})
    return raw["exact"] / 100, raw["f1"] / 100


def is_abstention(prediction: str) -> bool:
    """Whether the official scorer would read the prediction as empty."""
    return official().normalize_answer(prediction) == ""


def bootstrap_mean(values: dict[str, float], groups: dict[str, str]) -> tuple[float, float]:
    """95% interval for a mean, resampling whole pages: questions on one page are not independent."""
    by_group: dict[str, list[float]] = defaultdict(list)
    for key, value in values.items():
        by_group[groups[key]].append(value)
    totals = [(sum(v), len(v)) for v in by_group.values()]
    rng = random.Random(SEED)
    means = []
    for _ in range(DRAWS):
        draw = rng.choices(totals, k=len(totals))
        means.append(sum(t for t, _ in draw) / sum(n for _, n in draw))
    means.sort()
    return means[int(0.025 * DRAWS)], means[int(0.975 * DRAWS) - 1]


def summarize(questions: list[Question], predictions: dict[str, str]) -> dict:
    """Metrics for one condition. Every question must have a prediction."""
    missing = [q.id for q in questions if q.id not in predictions]
    if missing:
        raise ValueError(f"{len(missing)} questions have no prediction, for example {missing[0]}")
    scores = {q.id: score_one(q, predictions[q.id]) for q in questions}

    def block(items: list[Question]) -> dict:
        em = {q.id: scores[q.id][0] for q in items}
        low, high = bootstrap_mean(em, {q.id: q.page_id for q in items})
        abstained = [q for q in items if is_abstention(predictions[q.id])]
        unanswerable = [q for q in items if not q.answerable]
        right = sum(not q.answerable for q in abstained)
        return {
            "n": len(items),
            "em": sum(em.values()) / len(items),
            "em_ci": [low, high],
            "f1": sum(scores[q.id][1] for q in items) / len(items),
            "abstain_precision": right / len(abstained) if abstained else None,
            "abstain_recall": right / len(unanswerable) if unanswerable else None,
        }

    slices = {
        "all": questions,
        "pep": [q for q in questions if q.relation == "P39"],
        "other": [q for q in questions if q.relation != "P39"],
        "answerable": [q for q in questions if q.answerable],
        "unanswerable": [q for q in questions if not q.answerable],
    }
    return {name: block(items) for name, items in slices.items() if items}


def compare(questions: list[Question], ours: dict[str, str], baseline: dict[str, str]) -> dict:
    """Paired exact-match difference on the same questions."""
    diff = {q.id: score_one(q, ours[q.id])[0] - score_one(q, baseline[q.id])[0] for q in questions}
    low, high = bootstrap_mean(diff, {q.id: q.page_id for q in questions})
    return {
        "em_diff": sum(diff.values()) / len(diff),
        "em_diff_ci": [low, high],
        "better": sum(d > 0 for d in diff.values()),
        "worse": sum(d < 0 for d in diff.values()),
    }
