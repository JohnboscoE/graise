"""Run conditions over a split, one JSONL line per question, and print the scores."""

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import time
from contextlib import AsyncExitStack
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlparse

from .answer import Answer
from .config import DATA, EMBED_MODEL, FRESH, RESULTS, ROOT
from .llm import LLM, CannotCall, read_rows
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


def git(*args: str) -> str:
    """A git answer, or nothing outside a clone."""
    done = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else ""


def describe(args: argparse.Namespace, llm: LLM, replies: dict[str, int]) -> dict:
    """What produced these answers, so that a reader can tell a replay from a new run."""
    data = DATA / "dataset" / f"{args.split}.hard.json"
    return {
        "date": time.strftime("%Y-%m-%d"),
        "commit": git("rev-parse", "HEAD"),
        "uncommitted_code": bool(git("status", "--porcelain", "--", "src", "Makefile")),
        "split": args.split,
        "pages": args.pages,
        "office_pages_added": args.offices,
        "data_sha256": {data.name: hashlib.sha256(data.read_bytes()).hexdigest()},
        "model": llm.model,
        "endpoint": urlparse(os.environ.get("LLM_BASE_URL", "")).hostname if llm.client else None,
        "usd_per_million_tokens": llm.prices,
        "embedder": EMBED_MODEL,
        "passages": args.k,
        "workers": args.workers,
        "fresh": FRESH or None,
        "replies": replies,
    }


async def main() -> None:
    try:
        async with AsyncExitStack() as stack:
            await _main(stack)
    except* CannotCall as group:
        raise SystemExit(str(group.exceptions[0])) from None


async def _main(stack: AsyncExitStack) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--pages", type=int, help="size of the fixed page sample; all pages if left out")
    parser.add_argument("--offices", type=int, default=0, help="pages about political offices to add to the sample")
    parser.add_argument("--conditions", default="A,B")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()

    questions, pages = sample_pages(*load(args.split), args.pages, args.offices)
    used, new = {}, 0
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
        used |= llm.replies.used
        new += llm.replies.new
        s = summarize(questions, predictions)["all"]
        print(f"{name}: EM {s['em']:.1%} [{s['em_ci'][0]:.1%}, {s['em_ci'][1]:.1%}]  F1 {s['f1']:.1%}  n={s['n']}")
    print(f"replies from the model: {len(used) - new} saved earlier, {new} asked for now")
    meta = describe(args, llm, {"saved_earlier": len(used) - new, "asked_now": new})
    (args.out / "run_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    path = args.out / "replies.jsonl"  # published with the results, so that others can run this without a key
    kept = {row["key"]: row for row in read_rows(path)} if path.exists() else {}
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for _, row in sorted((kept | used).items()))


if __name__ == "__main__":
    asyncio.run(main())
