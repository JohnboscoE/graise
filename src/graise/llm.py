"""One LLM client for every condition and for SelfGraph's extraction, so that the
model, settings and accounting are the same everywhere."""

import asyncio
import json
import os
import time
from dataclasses import asdict, dataclass, field
from typing import TypeVar

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError
from pydantic import BaseModel, ValidationError

from .config import load_env

DEFAULT_MODEL = "qwen/qwen4-35b-a3b"
T = TypeVar("T", bound=BaseModel)


@dataclass
class Usage:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0  # USD, as billed by the provider
    seconds: float = 0.0  # summed over calls, without waits for a retry

    def add(self, other: "Usage") -> None:
        for name, value in asdict(other).items():
            setattr(self, name, getattr(self, name) + value)


@dataclass
class LLM:
    """Temperature 0, reasoning off. Counts every call, including ones whose output is rejected."""

    model: str
    client: AsyncOpenAI
    prices: tuple[float, float] | None = None  # USD per million tokens in, out; used when the provider bills no cost
    concurrency: int = 8
    usage: Usage = field(default_factory=Usage)

    def __post_init__(self) -> None:
        self._slots = asyncio.Semaphore(self.concurrency)

    @classmethod
    def from_env(cls, concurrency: int = 8) -> "LLM":
        load_env()
        key = os.environ.get("LLM_API_KEY")
        if not key:
            raise SystemExit("LLM_API_KEY is not set: copy .env.example to .env and fill it in")
        base = os.environ.get("LLM_BASE_URL") or "https://openrouter.ai/api/v1"
        prices = os.environ.get("LLM_PRICES")  # "in,out", needed only if the endpoint reports no cost
        return cls(
            model=os.environ.get("LLM_MODEL") or DEFAULT_MODEL,
            client=AsyncOpenAI(api_key=key, base_url=base, max_retries=0, timeout=120),
            prices=tuple(float(p) for p in prices.split(",")) if prices else None,
            concurrency=concurrency,
        )

    def _reasoning_off(self) -> dict:
        if "openrouter" in str(self.client.base_url):
            return {"reasoning": {"enabled": False}, "usage": {"include": True}}
        return {"enable_thinking": False}

    def _cost(self, usage) -> float:
        billed = getattr(usage, "cost", None)
        if billed is not None:
            return float(billed)
        if self.prices is None:
            raise RuntimeError("the endpoint reports no cost: set LLM_PRICES=in,out (USD per million tokens)")
        return (usage.prompt_tokens * self.prices[0] + usage.completion_tokens * self.prices[1]) / 1e6

    async def complete(self, system: str, user: str, schema: dict | None = None, max_tokens: int = 4096):
        """Return the reply text and what this one call used."""
        params: dict = {}
        if schema is not None:
            params["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "schema": schema},
            }
        for attempt in range(6):
            async with self._slots:
                start = time.perf_counter()
                try:
                    reply = await self.client.chat.completions.create(
                        model=self.model,
                        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                        temperature=0,
                        max_tokens=max_tokens,
                        extra_body=self._reasoning_off(),
                        **params,
                    )
                    seconds = time.perf_counter() - start
                    if not reply.choices:  # some gateways report an upstream failure in a 200 reply
                        raise APIConnectionError(message="reply without choices", request=None)
                    break
                except (RateLimitError, APIConnectionError) as exc:
                    error = exc
                except APIStatusError as exc:
                    if exc.status_code < 500:
                        raise
                    error = exc
            if attempt == 5:
                raise error
            await asyncio.sleep(min(2**attempt, 30))
        used = Usage(1, reply.usage.prompt_tokens, reply.usage.completion_tokens, self._cost(reply.usage), seconds)
        self.usage.add(used)
        if reply.choices[0].finish_reason == "length":
            raise ValueError(f"reply cut off at {max_tokens} tokens")
        return reply.choices[0].message.content or "", used

    async def parse(self, system: str, user: str, output: type[T], max_tokens: int = 8192) -> tuple[T, Usage]:
        """Get a reply that validates as the given type, asking once more if it does not."""
        schema = output.model_json_schema()
        system = f"{system}\n\nReply with one JSON object matching this schema:\n{json.dumps(schema)}"
        total, prompt = Usage(), user
        for attempt in range(2):
            text, used = await self.complete(system, prompt, schema, max_tokens)
            total.add(used)
            try:
                return output.model_validate_json(text[text.find("{") : text.rfind("}") + 1]), total
            except ValidationError as exc:
                if attempt:
                    raise
                prompt = f"{user}\n\nYour last reply was invalid: {str(exc)[:500]}\nReturn corrected JSON only."
        raise AssertionError("unreachable")

    async def generate(self, *, system: str, user: str, output: type[T]) -> T:
        """SelfGraph's LLM client protocol."""
        return (await self.parse(system, user, output))[0]
