"""Run conditions over a split, one JSONL line per question, and print the scores."""

import argparse
import asyncio
import json
import random
from dataclasses import asdict
from pathlib import Path

from .answer import Answer
from .config import RESULTS
from .llm import LLM
from .load import Question, load
from .score import SEED, score_one, summarize


def sample(questions: list[Question], n: int | None) -> list[Question]:
    """The same n questions every time; all of them when n is None."""
    if n is None:
        return questions
    chosen = set(random.Random(SEED).sample([q.id for q in questions], n))
    return [q for q in questions if q.id in chosen]


def record(question: Question, result: Answer, model: str) -> dict:
    em, f1 = score_one(question, result.prediction)
    return {
        "id": question.id,
        "question": question.text,
        "gold": list(question.targets),
        "prediction": result.prediction,
        "em": em,
        "f1": f1,
        "model": model,
        "seconds": round(result.retrieval_seconds + result.usage.seconds, 4),
        "retrieval_seconds": round(result.retrieval_seconds, 4),
        **{k: v for k, v in asdict(result.usage).items() if k != "seconds"},
        "trace": result.trace,
        "context": result.context,
    }


async def run(condition, questions: list[Question], model: str, out: Path, workers: int) -> dict[str, str]:
    """Answer the questions still missing from the file, so an interrupted run can continue."""
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in out.open(encoding="utf-8")] if out.exists() else []
    if stale := {r["model"] for r in rows} - {model}:
        raise SystemExit(f"{out} holds answers from {stale}; delete it to run {model}")
    done = {r["id"]: r["prediction"] for r in rows}
    todo = asyncio.Queue()
    for q in questions:
        if q.id not in done:
            todo.put_nowait(q)

    with out.open("a", encoding="utf-8") as f:

        async def worker() -> None:
            while not todo.empty():
                q = todo.get_nowait()
                result = await condition(q)
                f.write(json.dumps(record(q, result, model), ensure_ascii=False) + "\n")
                f.flush()
                done[q.id] = result.prediction
                if len(done) % 100 == 0:
                    print(f"  {out.stem}: {len(done)}/{len(questions)}", flush=True)

        async with asyncio.TaskGroup() as group:
            for _ in range(workers):
                group.create_task(worker())
    return {q.id: done[q.id] for q in questions}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--sample", type=int)
    parser.add_argument("--conditions", default="A,B")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()

    questions, pages = load(args.split)
    questions = sample(questions, args.sample)
    for name in args.conditions.split(","):
        llm = LLM.from_env(args.workers)
        if name == "A":
            from .baseline_vector import VectorRAG

            condition = VectorRAG(args.split, pages, llm, args.k)
        elif name == "B":
            from .whole_page import WholePage

            condition = WholePage(pages, llm)
        else:
            raise SystemExit(f"unknown condition {name}")
        predictions = await run(condition, questions, llm.model, args.out / f"{name}.jsonl", args.workers)
        s = summarize(questions, predictions)["all"]
        print(f"{name}: EM {s['em']:.1%} [{s['em_ci'][0]:.1%}, {s['em_ci'][1]:.1%}]  F1 {s['f1']:.1%}  n={s['n']}")


if __name__ == "__main__":
    asyncio.run(main())
