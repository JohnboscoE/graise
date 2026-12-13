"""Condition B, a reference row: the full page the question is about, chosen for the model."""

from .answer import Answer, answer
from .llm import LLM
from .load import Page, Question


class WholePage:
    def __init__(self, pages: dict[str, Page], llm: LLM) -> None:
        self.pages, self.llm = pages, llm

    async def __call__(self, question: Question) -> Answer:
        page = self.pages[question.page_id]
        context = f"{page.name}\n\n{page.text}"
        prediction, usage = await answer(self.llm, question.text, context)
        return Answer(prediction, context, usage, 0.0, {"page": page.id})
