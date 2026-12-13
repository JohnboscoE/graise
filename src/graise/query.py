"""Condition D, Graise: the LLM reads the question, HydraDB checks the dates, the LLM words the answer."""

import re
import time

from pydantic import BaseModel
from selfgraph import SelfGraph

from .answer import Answer, answer
from .dates import MAX, MIN, interval
from .graph import RELATIONS, Fact, facts
from .llm import LLM, Usage
from .load import Question

PARSE = (
    """Turn a question into a lookup of dated facts. Reply with compact JSON:
- subject: the person, organization, place or thing the question gives, copied exactly. Not the thing it asks for.
- types: the types of fact that could answer it, the most likely first, at most 3.
- start, end: the first and last moment the question asks about, each YYYY, YYYY-MM or YYYY-MM-DD, or ".." if open.
  "in 1999" is 1999 and 1999. "before 1999" is .. and 1999. "after 1999" is 1999 and ... "early 1990s" is 1990 and 1993.

Types:
"""
    + "\n".join(f"- {kind}: {covers}" for kind, (_, covers) in RELATIONS.items())
)


class Lookup(BaseModel):
    subject: str
    types: list[str]
    start: str
    end: str


def best_first(found: list[Fact], window: tuple[int, int] | None) -> list[Fact]:
    """Facts that fit the asked time best come first: true for most of it, with a recorded end, begun latest.

    "After 1993" asks about the time right after 1993, so with one side open only the other side counts."""
    if window is None:
        return sorted(found, key=lambda f: (-f.low, f.high))
    low, high = window
    if high == MAX:
        high = low
    elif low == MIN:
        low = high

    def fit(f: Fact) -> tuple:
        shared = max(0, min(f.high, high) - max(f.low, low) + 1) / (high - low + 1)
        return -round(shared, 1), f.high == MAX, -f.low

    return sorted(found, key=fit)


def render(name: str, found: list[Fact], lookup: Lookup | None, other_types: bool = False) -> str:
    """One subject's facts as the model sees them, best first."""
    if lookup:
        checked = (
            f"the database found these facts for {lookup.start} to {lookup.end}. Their dates are already checked: each "
            "overlaps that time. The best fit comes first. One without a recorded end may have ended before it."
        )
    else:
        checked = "facts from the database, at any time."
    if other_types:
        checked += " None is filed under the type asked for, but the answer may be filed under another type."
    lines, shown = [f"{name}: {checked}"], set()
    for fact in found:
        kind = fact.relation.replace("_", " ").lower()
        period = f"{fact.start if fact.low else 'not recorded'} to {fact.end if fact.high != MAX else 'not recorded'}"
        lines.append(f"- {kind}: {fact.value} | {period}" + (f" | {fact.source}" if fact.source not in shown else ""))
        shown |= {fact.source, ""}
    return "\n".join(lines)


class Graise:
    def __init__(self, graph: SelfGraph, ns: str, llm: LLM, dated: bool = True) -> None:
        self.graph, self.ns, self.llm = graph, ns, llm
        self.dated = dated  # False is condition E: the same lookup without the date check

    async def subjects(self, name: str) -> list:
        """The pages' subjects with this name; the closest names if none has it exactly."""
        for fuzzy in (False, True):
            found = await self.graph.entities.find(name, fuzzy=fuzzy, limit=10)
            entities = [match.entity for match in found]
            if pages := [e for e in entities if (e.properties or {}).get("page")]:
                return pages if not fuzzy else pages[:1]
        return []

    async def __call__(self, question: Question) -> Answer:
        lookup, usage = await self.llm.parse(PARSE, question.text, Lookup, max_tokens=300)
        start = time.perf_counter()
        window = interval(lookup.start, lookup.end) if self.dated else None
        types = [t for t in lookup.types if t in RELATIONS]
        subjects = await self.subjects(re.sub(r"'s?$", "", lookup.subject.strip()))
        found: list[tuple[str, Fact]] = []
        for wanted in (types, []):  # any type, if extraction filed the fact under another one
            for subject in subjects:
                found += [(subject.name, f) for f in await facts(self.graph, self.ns, subject.id, wanted, window)]
            if found:
                break
        seconds = time.perf_counter() - start
        trace = {"lookup": lookup.model_dump(), "subjects": [s.id for s in subjects], "facts": [f.id for _, f in found]}
        if not found:  # nothing recorded for that person and time: abstain without another call
            return Answer("", "", usage, seconds, trace)
        names = dict.fromkeys(name for name, _ in found)
        context = "\n\n".join(
            render(n, best_first([f for name, f in found if name == n], window), lookup if window else None, not wanted)
            for n in names
        )
        prediction, used = await answer(self.llm, question.text, context)
        total = Usage()
        total.add(usage)
        total.add(used)
        return Answer(prediction, context, total, seconds, trace)
