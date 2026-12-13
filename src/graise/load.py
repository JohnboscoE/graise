"""TimeQA loaders."""

import json
from dataclasses import dataclass
from functools import cached_property, lru_cache

from .config import DATA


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


def passages(pages: dict[str, Page]) -> list[Passage]:
    """One passage per paragraph. Each names its page and section, because over a
    third of paragraphs never name their subject and vector search would miss them."""
    out = []
    for page in pages.values():
        for i, (title, text) in enumerate(page.paragraphs):
            out.append(Passage(f"{page.id}#p{i}", page.id, f"{page.name} | {title} | {text}"))
    return out
