"""Condition A: vector RAG over every passage of the pages in the run."""

import time

import numpy as np

from .answer import Answer, answer
from .embed import model, vectors
from .llm import LLM
from .load import Page, Question, passages


class VectorRAG:
    def __init__(self, split: str, pages: dict[str, Page], llm: LLM, k: int) -> None:
        self.items = passages(pages)
        self.vectors = vectors(split, self.items)
        self.encoder = model()
        self.llm, self.k = llm, k

    def retrieve(self, question: str) -> list[tuple[int, float]]:
        query = next(iter(self.encoder.query_embed(question)))
        scores = self.vectors @ (query / np.linalg.norm(query))
        return [(int(i), float(scores[i])) for i in np.argsort(-scores)[: self.k]]

    async def __call__(self, question: Question) -> Answer:
        start = time.perf_counter()
        hits = self.retrieve(question.text)
        seconds = time.perf_counter() - start
        context = "\n\n".join(self.items[i].text for i, _ in hits)
        prediction, usage = await answer(self.llm, question.text, context)
        trace = {"passages": [{"id": self.items[i].id, "score": round(s, 4)} for i, s in hits]}
        return Answer(prediction, context, usage, seconds, trace)
