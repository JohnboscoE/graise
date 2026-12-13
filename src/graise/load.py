"""TimeQA loaders."""

import json
import random
from dataclasses import dataclass
from functools import cached_property, lru_cache

from .config import DATA

SEED = 13


@dataclass(frozen=True)
class Page:
    id: str  # e.g. /wiki/Ian_Gibson_(politician)
    paragraphs: tuple[tuple[str, str], ...]  # (section title, text)
    text: str

    @cached_property
    def name(self) -> str:
        return self.id.removeprefix("/wiki/").replace("_", " ")


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    targets: tuple[str, ...]
    page_id: str
    relation: str  # Wikidata code, used only to slice the results

    @property
    def answerable(self) -> bool:
        return self.targets != ("",)


@dataclass(frozen=True)
class Passage:
    id: str  # page id + paragraph number
    page_id: str
    text: str


@lru_cache
def load(split: str) -> tuple[list[Question], dict[str, Page]]:
    """Read the hard questions of a split and the pages they are asked about."""
    questions: list[Question] = []
    pages: dict[str, Page] = {}
    # Read in one go: line by line is many times slower on a Windows drive under WSL.
    for line in (DATA / "dataset" / f"{split}.hard.json").read_bytes().splitlines():
        row = json.loads(line)
        page_id, relation, _ = row["idx"].split("#")
        questions.append(Question(row["idx"], row["question"], tuple(row["targets"]), page_id, relation))
        if page_id not in pages:
            paragraphs = tuple((p["title"].strip(), p["text"].strip()) for p in row["paragraphs"])
            pages[page_id] = Page(page_id, paragraphs, row["context"])
    return questions, pages


def sample_pages(
    questions: list[Question], pages: dict[str, Page], n: int | None, offices: int = 0
) -> tuple[list[Question], dict[str, Page]]:
    """The same n random pages every time, with all their questions. A larger sample contains the smaller ones.

    offices adds that many random pages from the rest that are asked about political offices, the case Graise is for.
    Pages are sampled, not questions, because extraction is paid for by the page."""
    if n is None:
        return questions, pages

    def shuffled(ids) -> list[str]:
        order = sorted(ids)
        random.Random(SEED).shuffle(order)
        return order

    chosen = set(shuffled(pages)[:n])
    chosen |= set(shuffled({q.page_id for q in questions if q.relation == "P39"} - chosen)[:offices])
    return [q for q in questions if q.page_id in chosen], {k: v for k, v in pages.items() if k in chosen}


def passages(pages: dict[str, Page]) -> list[Passage]:
    """One passage per paragraph. Each names its page and section, because over a
    third of paragraphs never name their subject and vector search would miss them."""
    out = []
    for page in pages.values():
        for i, (title, text) in enumerate(page.paragraphs):
            out.append(Passage(f"{page.id}#p{i}", page.id, f"{page.name} | {title} | {text}"))
    return out
