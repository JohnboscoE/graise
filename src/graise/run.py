"""Run conditions over a split, one JSONL line per question, and print the scores."""

import argparse
import asyncio
import json
from contextlib import AsyncExitStack
from dataclasses import asdict
from pathlib import Path

from .answer import Answer
from .config import RESULTS
from .llm import LLM
from .load import Question, load, sample_pages
from .score import score_one, summarize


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
    async with AsyncExitStack() as stack:
        await _main(stack)


async def _main(stack: AsyncExitStack) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--pages", type=int, help="size of the fixed page sample; all pages if left out")
    parser.add_argument("--conditions", default="A,B")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()

    questions, pages = sample_pages(*load(args.split), args.pages)
    for name in args.conditions.split(","):
        llm = LLM.from_env(args.workers)
        if name == "A":
            from .baseline_vector import VectorRAG

            condition = VectorRAG(args.split, pages, llm, args.k)
        elif name == "B":
            from .whole_page import WholePage

            condition = WholePage(pages, llm)
        elif name in ("D", "E"):
            from .graph import connect
            from .ingest import namespace
            from .query import Graise

            ns = namespace(args.split, llm.model)
            graph = await stack.enter_async_context(connect(ns))
            condition = Graise(graph, ns, llm, dated=name == "D")
        else:
            raise SystemExit(f"unknown condition {name}")
        predictions = await run(condition, questions, llm.model, args.out / f"{name}.jsonl", args.workers)
        s = summarize(questions, predictions)["all"]
        print(f"{name}: EM {s['em']:.1%} [{s['em_ci'][0]:.1%}, {s['em_ci'][1]:.1%}]  F1 {s['f1']:.1%}  n={s['n']}  cost ${llm.usage.cost:.3f}")


if __name__ == "__main__":
    asyncio.run(main())
