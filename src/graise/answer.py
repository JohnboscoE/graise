"""The answer step shared by every condition: same model, same prompt, different context."""

from dataclasses import dataclass, field

from .llm import LLM, Usage

SYSTEM = """You answer questions about people and organizations from the given context only.
- The question names a time. Use a fact only if it was true during at least part of that time.
- Reply with the answer alone: the shortest complete name or phrase, copied as the context writes it,
  without an abbreviation in brackets after it.
- If several answers are correct, reply with one.
- If the context does not give an answer for that time, reply NONE."""


@dataclass
class Answer:
    prediction: str  # "" means the condition abstained
    context: str
    usage: Usage = field(default_factory=Usage)
    retrieval_seconds: float = 0.0
    trace: dict = field(default_factory=dict)  # what the answer rests on: passages or graph facts


def clean(reply: str) -> str:
    text = reply.strip().strip('"').strip()
    return "" if text.upper().rstrip(".") == "NONE" else text


async def answer(llm: LLM, question: str, context: str) -> tuple[str, Usage]:
    reply, usage = await llm.complete(SYSTEM, f"Context:\n{context}\n\nQuestion: {question}", max_tokens=200)
    return clean(reply), usage
