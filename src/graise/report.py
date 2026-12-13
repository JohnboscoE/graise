"""Rebuild every table from the recorded answers: results/<run>/*.jsonl to summary.json, summary.md and site.json.

Scores are computed again from the predictions with TimeQA's own functions; nothing is copied from the run."""

import argparse
import json
import math
from pathlib import Path

from .config import RESULTS
from .llm import read_rows
from .load import Question, load, sample_pages
from .score import compare, slices, summarize

NAMES = {"A": "Vector RAG", "B": "Whole page", "D": "Graise", "E": "Graise without the date check"}
SLICES = {
    "all": "All questions",
    "answerable": "Questions with an answer",
    "unanswerable": "Questions with no answer",
    "pep": "Political offices",
    "other": "Everything else",
}


def percentile(values: list[float], share: float) -> float:
    """Nearest rank, so the result is always a time that was measured."""
    return sorted(values)[max(0, math.ceil(share * len(values)) - 1)]


def effort(rows: list[dict]) -> dict:
    """What one question takes to answer: money, time and tokens."""
    n = len(rows)
    return {
        "cost": sum(r["cost"] for r in rows) / n,
        "seconds_p50": percentile([r["seconds"] for r in rows], 0.5),
        "seconds_p95": percentile([r["seconds"] for r in rows], 0.95),
        "lookup_seconds_p50": percentile([r["retrieval_seconds"] for r in rows], 0.5),
        "lookup_seconds_p95": percentile([r["retrieval_seconds"] for r in rows], 0.95),
        "tokens_in": sum(r["tokens_in"] for r in rows) / n,
        "tokens_out": sum(r["tokens_out"] for r in rows) / n,
    }


def build(questions: list[Question], runs: dict[str, dict[str, dict]], ingest: dict, meta: dict) -> dict:
    """All numbers of a report. runs holds each condition's recorded rows by question id."""
    predictions = {c: {key: row["prediction"] for key, row in rows.items()} for c, rows in runs.items()}
    graph = ingest["usage"]["cost"] / len(questions)
    conditions = {}
    for c, rows in runs.items():
        used = effort([rows[q.id] for q in questions])
        used["graph_cost"] = graph if c in "DE" else 0.0
        conditions[c] = {"name": NAMES[c], "effort": used, "slices": summarize(questions, predictions[c])}
    pairs = [(a, b) for a, b in (("D", "A"), ("D", "E")) if a in runs and b in runs]
    compared = {
        f"{a}-{b}": {s: compare(items, predictions[a], predictions[b]) for s, items in slices(questions).items()}
        for a, b in pairs
    }
    return {
        "run": meta,
        "questions": len(questions),
        "pages": len({q.page_id for q in questions}),
        "graph": {k: ingest[k] for k in ("facts", "failed_chunks", "usage")},
        "conditions": conditions,
        "compared": compared,
    }


def percent(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def points(x: float, ci: list[float]) -> str:
    return f"{100 * x:+.1f} ({100 * ci[0]:+.1f} to {100 * ci[1]:+.1f})"


def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(r) + " |" for r in [head, ["---"] * len(head), *rows])


def example(title: str, question: Question, runs: dict[str, dict[str, dict]]) -> str:
    """One question with both answers and the facts Graise's answer rests on."""
    ours, rag = runs["D"][question.id], runs["A"][question.id]
    facts = [line for line in ours["context"].splitlines() if line.startswith("- ")][:3]
    lines = [
        f"**{title}** {question.text}",
        "",
        f"- TimeQA's answer: {' or '.join(t for t in question.targets if t) or 'none'}",
        f"- Vector RAG: {rag['prediction'] or 'no answer'}",
        f"- Graise: {ours['prediction'] or 'no answer'}",
        "",
        "Graise's path, as `kind: value | start to end | source`, best fit first:",
        "",
        "```text",
        ours["trace"]["lookup"]["subject"],
        *(facts or ["(no fact of that kind covers the time, so it gave no answer)"]),
        "```",
    ]
    return "\n".join(lines)


def markdown(s: dict, questions: list[Question], runs: dict[str, dict[str, dict]]) -> str:
    run, conditions, compared = s["run"], s["conditions"], s["compared"]
    final = run["split"] == "test"
    out = [
        "# Results",
        "",
        f"{s['questions']} questions on {s['pages']} pages of TimeQA's hard {run['split']} file: {sample(s)}. "
        + ("This is the final test." if final else "**These are practice questions, also used for tuning. The final test has not been run.**"),
        "",
        "Written by `make report` from the recorded answers. Do not edit it by hand.",
        "",
        "## Accuracy",
        "",
        "Scored with TimeQA's own functions. Exact match needs the same words as the benchmark's answer; F1 gives part of "
        "the score for part of the words.",
    ]
    for part, title in SLICES.items():
        blocks = [(c["name"], c["slices"][part]) for c in conditions.values() if part in c["slices"]]
        if not blocks:
            continue
        rows = [[n, f"{percent(b['em'])} ({percent(b['em_ci'][0])} to {percent(b['em_ci'][1])})", percent(b["f1"])] for n, b in blocks]
        out += ["", f"**{title}** ({blocks[0][1]['n']})", "", table(["", "Exact match (95% range)", "F1"], rows)]
    for pair, parts in compared.items():
        ours, other = (conditions[c]["name"] for c in pair.split("-"))
        rows = [
            [SLICES[p], str(d["n"]), points(d["em_diff"], d["em_diff_ci"]), points(d["f1_diff"], d["f1_diff_ci"])]
            + [f"{d['better']} / {d['worse']}"]
            for p, d in parts.items()
        ]
        out += [
            "",
            f"## {ours} minus {other[0].lower() + other[1:] if pair == 'D-A' else 'the same without the date check'}",
            "",
            table(["", "Questions", "Exact match, points", "F1, points", "Won / lost"], rows),
        ]
        if pair == "D-E":
            out += ["", "Without the date check, HydraDB returns all of the person's facts of that kind and the model compares the dates itself."]
    out += [
        "",
        "Ranges are 95%, from resampling whole pages 2,000 times, because questions on one page are not independent. A range "
        "that includes 0 does not show a difference. Won and lost count exact matches that only one side got.",
        "",
        "## Giving no answer",
        "",
        table(
            ["", "Right when it gave none", "Unanswerable questions left unanswered"],
            [[c["name"], percent(c["slices"]["all"]["abstain_precision"]), percent(c["slices"]["all"]["abstain_recall"])] for c in conditions.values()],
        ),
        "",
        "## Cost and time per question",
        "",
        table(
            ["", "Answering", "Graph, shared out", "Total", "Typical time", "Slowest 5% from", "Of which search", "Tokens in / out"],
            [
                [c["name"], f"${e['cost']:.4f}", f"${e['graph_cost']:.4f}", f"${e['cost'] + e['graph_cost']:.4f}"]
                + [f"{e['seconds_p50']:.1f} s", f"{e['seconds_p95']:.1f} s", f"{1000 * e['lookup_seconds_p50']:.0f} ms"]
                + [f"{e['tokens_in']:.0f} / {e['tokens_out']:.0f}"]
                for c in conditions.values()
                for e in [c["effort"]]
            ],
        ),
        "",
        f"Building the graph took {s['graph']['usage']['calls']} model calls and ${s['graph']['usage']['cost']:.2f} for "
        f"{s['graph']['facts']} dated facts. It is paid once, so its share falls as more questions are asked. Vector RAG's "
        "embeddings were made on a laptop and are counted as free.",
        "",
        "The model's time and cost are those of the original call. Search time is measured in each run.",
    ]
    if "A" in runs and "D" in runs:
        won = [q for q in questions if runs["D"][q.id]["em"] > runs["A"][q.id]["em"] and q.answerable]
        lost = [q for q in questions if runs["D"][q.id]["em"] < runs["A"][q.id]["em"]]
        out += ["", "## Examples", "", "The first question in the file that only one side got right, each way round."]
        out += ["", example("Only Graise was right.", won[0], runs)] if won else []
        out += ["", example("Only vector RAG was right.", lost[0], runs)] if lost else []
    replies, prices = run["replies"], run["usd_per_million_tokens"]
    out += [
        "",
        "## How it was run",
        "",
        table(
            ["", ""],
            [
                ["Date", run["date"]],
                ["Code", f"`{run['commit'][:10] or 'unknown'}`" + (" with uncommitted changes" if run["uncommitted_code"] else "")],
                ["Model", f"`{run['model']}`, temperature 0, for reading pages, reading questions and answering"],
                ["Prices", f"${prices[0]:g} in and ${prices[1]:g} out per million tokens" if prices else "as billed, or as recorded with each reply"],
                ["Replies from the model", f"{replies['saved_earlier']} saved earlier, {replies['asked_now']} asked for in this run"],
                ["Embeddings", f"`{run['embedder']}`, {run['passages']} nearest passages"],
                ["Questions at a time", str(run["workers"])],
                *([f"`{name}`", f"sha256 `{digest}`"] for name, digest in run["data_sha256"].items()),
            ],
        ),
    ]
    return "\n".join(out) + "\n"


def sample(s: dict) -> str:
    """How the pages were chosen."""
    run, added = s["run"], s["run"]["office_pages_added"]
    if run["pages"] is None:
        return "the whole file"
    drawn = f"{run['pages']} drawn at random"
    return drawn + (f", plus {added} drawn at random from the other pages about political offices" if added else "")


def site(s: dict) -> dict:
    """The few numbers the demo site shows."""
    rag, ours = (s["conditions"][c]["slices"] for c in "AD")
    rows = [("Exact match", "all", "em"), ("Partial match (F1)", "all", "f1"), ("Partial match, questions with an answer", "answerable", "f1")]
    rows += [("Exact match, public offices", "pep", "em"), ("Exact match, questions without an answer", "unanswerable", "em")]
    return {
        "label": "This is the final test." if s["run"]["split"] == "test" else "Practice questions. The final test has not been run yet.",
        "questions": s["questions"],
        "pages": s["pages"],
        "rows": [{"name": n, "rag": percent(rag[p][m]), "graise": percent(ours[p][m])} for n, p, m in rows if p in rag],
    }


def same_answers(ours: dict[str, dict[str, dict]], folder: Path) -> list[str]:
    """How a rerun compares with the published answers, question by question."""
    lines = []
    for c, rows in ours.items():
        path = folder / f"{c}.jsonl"
        if path.exists():
            known = {r["id"]: r["prediction"] for r in read_rows(path)}
            both = [key for key in rows if key in known]
            same = sum(rows[key]["prediction"] == known[key] for key in both)
            lines.append(f"{NAMES[c]}: {same} of {len(both)} answers are the same as in {folder.name}/{path.name}")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    runs = {c: {r["id"]: r for r in read_rows(path)} for c in NAMES if (path := args.folder / f"{c}.jsonl").exists()}
    if not runs:
        raise SystemExit(f"no recorded answers in {args.folder}; run `make eval` first")
    meta, ingest = (json.loads((args.folder / f"{n}.json").read_text(encoding="utf-8")) for n in ("run_meta", "ingest"))
    # questions and gold answers come from the benchmark file, not from the recorded rows
    questions, _ = sample_pages(*load(meta["split"]), meta["pages"], meta["office_pages_added"])
    summary = build(questions, runs, ingest, meta)
    (args.folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (args.folder / "summary.md").write_text(markdown(summary, questions, runs), encoding="utf-8")
    if {"A", "D"} <= set(runs):
        (args.folder / "site.json").write_text(json.dumps(site(summary), indent=2) + "\n", encoding="utf-8")
    for c in summary["conditions"].values():
        print(f"{c['name']:<30} exact match {percent(c['slices']['all']['em'])}  F1 {percent(c['slices']['all']['f1'])}")
    published = RESULTS / meta["split"]
    if args.folder.resolve() != published.resolve():
        print(*same_answers(runs, published), sep="\n")
    print(f"Tables: {args.folder / 'summary.md'}")


if __name__ == "__main__":
    main()
