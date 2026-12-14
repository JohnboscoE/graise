"""Graise on your own text: the model reads it, HydraDB stores the dated facts and checks one day.

Without arguments it uses demo/example.txt, whose reply from the model is saved, so it needs no key."""

import argparse
import asyncio
import hashlib
import re
from pathlib import Path

from openai import APIError

from .config import CACHE, ROOT
from .dates import Fact, bound
from .graph import connect, facts, set_columns, to_stints
from .ingest import extract, namespace
from .llm import LLM, CannotCall, NoKey
from .load import Page
from .verdict import YEAR, verdict

EXAMPLE = ROOT / "demo" / "example.txt", "Mara Ellison", "2015-03-10"
POST = "HELD_POSITION"
ANSWERS = {
    "held": "Yes. {name} held a post on {date}.",
    "unclear": "Possibly. The text does not say exactly when the post began or ended.",
    "open": "Not confirmed. One side of the post's dates is not in the text.",
    "recent": "No, but {name} left a post in the 12 months before {date}, or may have.",
    "none": "Nothing in this text puts {name} in a post on {date}, or in the 12 months before. That is not proof of none.",
}
NOTES = {"held": "held on this day", "unclear": "date not exact enough", "open": "dates incomplete"} | {
    "recent": "ended in the 12 months before"
}


def line(fact: Fact) -> str:
    start, end = ("not recorded" if d == ".." else d for d in (fact.start, fact.end))
    return f"{fact.value} ({start} to {end})"


def evidence(fact: Fact, text: str) -> tuple[str, bool]:
    """The sentence to show for a fact, "" if none names it, and whether that sentence gives the fact's dates.

    The stored sentence names the post in full. A later spell is often worded shorter ("returned as Attorney
    General in 2019"), so if the stored one has no year of the period, look for one that does and shares a word."""
    years = {d[:4] for d in (fact.start, fact.end) if d != ".."}
    if any(y in fact.source for y in years):
        return fact.source, True
    words = {w for w in re.findall(r"\w{5,}", fact.value.lower())}
    dated = [s for s in re.split(r"(?<=[.!?]) +", text) if any(y in s for y in years) and words & set(re.findall(r"\w+", s.lower()))]
    if dated:
        return max(dated, key=lambda s: len(words & set(re.findall(r"\w+", s.lower())))), True
    return fact.source, False


def quote(fact: Fact, text: str) -> str:
    """The same for the terminal, with a warning if the sentence does not give the fact's dates."""
    sentence, dated = evidence(fact, text)
    if dated:
        return sentence
    if sentence:
        return f"{sentence} [names the post, not its dates: check them in the text]"
    return "no single sentence names this post: check it in the text"


async def run(text: str, name: str, date: str, llm: LLM) -> str:
    day = bound(date, upper=False)
    if not day or len(date) != 10:
        raise SystemExit("DATE must be a day, written YYYY-MM-DD")
    # Each text gets its own graph, so facts from two texts never mix.
    ns = f"{namespace('own', llm.model)}-{hashlib.sha256(f'{name}|{text}'.encode()).hexdigest()[:12]}"
    folder = CACHE / f"extract-{ns}"
    folder.mkdir(parents=True, exist_ok=True)
    page = Page(name, (), text)
    got = await extract(page, llm, folder)
    found, columns = to_stints(got.facts, page)
    out = [f"{len(text.split())} words read by {llm.model} (${got.usage.cost:.4f}), {len(columns)} dated facts stored in HydraDB"]
    if got.failed:
        out.append(f"Warning: {len(got.failed)} part(s) of the text could not be read, so facts may be missing.")
    posts, near = [], []
    if columns:
        async with connect(ns) as graph:
            await graph.insert.text(text, source_id=page.id, facts=found)
            await set_columns(graph, ns, columns)
            subject = columns[0]["subject"]
            posts = await facts(graph, ns, subject, [POST], None)
            near = await facts(graph, ns, subject, [POST], (day - YEAR, day))
    best, roles = verdict(near, day)
    out += ["", f"Posts found for {name}:"] + [f"  {line(f)}" for f in posts] if posts else ["", "No dated posts found."]
    out += ["", ANSWERS[best].format(name=name, date=date)]
    for fact, status in roles:
        out += [f"  {line(fact)}: {NOTES[status]}", f"    Source: {quote(fact, text)}"]
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", type=Path, help="a plain text file about one person")
    parser.add_argument("--person", help="the person's name")
    parser.add_argument("--date", help="the day to check, YYYY-MM-DD")
    args = parser.parse_args()
    given = args.text, args.person, args.date
    if any(given[:2]) and not all(given):
        raise SystemExit('Give all three: make try TEXT=file.txt PERSON="Full Name" DATE=YYYY-MM-DD')
    path, name, date = (g or e for g, e in zip(given, EXAMPLE))
    if not path.is_file():
        raise SystemExit(f"There is no file {path}")
    text = " ".join(path.read_text(encoding="utf-8-sig").split())
    print(f"Did {name} hold a post on {date}?\n", flush=True)
    try:
        print(asyncio.run(run(text, name, date, LLM.from_env())))
    except NoKey:
        raise SystemExit(
            "The model has not read this text yet. To ask it, copy .env.example to .env and fill in LLM_API_KEY, "
            "LLM_BASE_URL and LLM_MODEL. `make try` alone runs an example that needs no key."
        )
    except CannotCall as exc:
        raise SystemExit(str(exc))
    except APIError as exc:
        raise SystemExit(f"The model's endpoint refused the request: {exc}")


if __name__ == "__main__":
    main()
