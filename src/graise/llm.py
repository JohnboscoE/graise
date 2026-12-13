"""One LLM client for every condition and for SelfGraph's extraction, so that the
model, settings and accounting are the same everywhere."""

import asyncio
import hashlib
import json
import os
import time
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import TypeVar

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError
from pydantic import BaseModel, ValidationError

from .config import FRESH, HOME, REPLIES, RESULTS, load_env

DEFAULT_MODEL = "qwen3.8-max"  # the model of the published results
LEDGER = HOME / "spend.tsv"
T = TypeVar("T", bound=BaseModel)


class CannotCall(RuntimeError):
    """The model cannot be asked, and trying again will not help."""


class NoKey(CannotCall):
    """A reply is needed that is not among the saved ones, and there is no API key."""


class BudgetExceeded(CannotCall):
    """The next call could take total spending past LLM_BUDGET."""


class Ledger:
    """Every call's cost, kept across runs, so that a spending cap covers the whole project."""

    def __init__(self, path: Path, limit: float | None) -> None:
        self.path, self.limit = path, limit
        lines = path.read_text().splitlines() if path.exists() else []
        self.spent = sum(float(line.split("\t")[-1]) for line in lines)

    def check(self) -> None:
        if self.limit is not None and self.spent >= self.limit:
            raise BudgetExceeded(f"spent ${self.spent:.2f} of the ${self.limit:.2f} limit (LLM_BUDGET)")

    def add(self, model: str, usage: "Usage") -> None:
        self.spent += usage.cost
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(f"{time.time():.0f}\t{model}\t{usage.tokens_in}\t{usage.tokens_out}\t{usage.cost:.8f}\n")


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


class Replies:
    """Replies already paid for, with what they used. Temperature is 0, so asking again only costs money.

    The published files come with the repository, so that `make eval` runs without a key."""

    def __init__(self, path: Path, published: Iterable[Path] = ()) -> None:
        self.path = path
        self.known = {row["key"]: row for file in (*published, path) if file.exists() for row in read_rows(file)}
        self.used: dict[str, dict] = {}  # what this run needed, to publish with its results
        self.new = 0  # how many of them were asked for now

    @staticmethod
    def key(*parts) -> str:
        return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()

    def get(self, key: str) -> tuple[str, Usage] | None:
        row = self.known.get(key)
        if row is None:
            return None
        self.used[key] = row
        return row["text"], Usage(**row["usage"])

    def put(self, key: str, text: str, usage: Usage) -> None:
        self.known[key] = self.used[key] = row = {"key": key, "text": text, "usage": asdict(usage)}
        self.new += 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@dataclass
class LLM:
    """Temperature 0, reasoning off. Counts every call, including ones whose output is rejected.

    A saved reply counts with the tokens, cost and time of the original call, so reports do not change on a rerun."""

    model: str
    client: AsyncOpenAI | None  # None without an API key: only saved replies can be used
    prices: tuple[float, float] | None = None  # USD per million tokens in, out; used when the provider bills no cost
    concurrency: int = 8
    ledger: Ledger | None = None
    replies: Replies | None = None
    usage: Usage = field(default_factory=Usage)

    def __post_init__(self) -> None:
        self._slots = asyncio.Semaphore(self.concurrency)

    @classmethod
    def from_env(cls, concurrency: int = 8) -> "LLM":
        load_env()
        key = os.environ.get("LLM_API_KEY")
        base = os.environ.get("LLM_BASE_URL") or "https://openrouter.ai/api/v1"
        prices = os.environ.get("LLM_PRICES")  # "in,out", needed only if the endpoint reports no cost
        return cls(
            model=os.environ.get("LLM_MODEL") or DEFAULT_MODEL,
            client=AsyncOpenAI(api_key=key, base_url=base, max_retries=0, timeout=120) if key else None,
            prices=tuple(float(p) for p in prices.split(",")) if prices else None,
            concurrency=concurrency,
            ledger=Ledger(LEDGER, float(os.environ["LLM_BUDGET"]) if os.environ.get("LLM_BUDGET") else None),
            replies=Replies(REPLIES, [] if FRESH else sorted(RESULTS.glob("*/replies.jsonl"))),
        )

    def fork(self) -> "LLM":
        """The same client, rate limit and spending cap with its own usage count."""
        twin = replace(self, usage=Usage())
        twin._slots = self._slots
        return twin

    def _reasoning_off(self) -> dict:
        if "openrouter" in str(self.client.base_url):
            return {"reasoning": {"enabled": False}, "usage": {"include": True}}
        # a setting of Qwen's own endpoints; others may refuse a request that has it
        return {"enable_thinking": False} if "qwen" in self.model.lower() else {}

    def _cost(self, usage) -> float:
        billed = getattr(usage, "cost", None)
        if billed is not None:
            return float(billed)
        if self.prices is None:
            raise CannotCall("The endpoint reports no cost. Set LLM_PRICES=in,out in .env (USD per million tokens).")
        return (usage.prompt_tokens * self.prices[0] + usage.completion_tokens * self.prices[1]) / 1e6

    async def complete(self, system: str, user: str, schema: dict | None = None, max_tokens: int = 4096):
        """Return the reply text and what this one call used."""
        params: dict = {}
        if schema is not None:
            params["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "schema": schema},
            }
        key = Replies.key(self.model, system, user, schema, max_tokens)
        if self.replies and (saved := self.replies.get(key)):
            self.usage.add(saved[1])
            return saved
        if self.client is None:
            raise NoKey(
                f"This run needs a reply from {self.model} that is not saved. Put LLM_API_KEY, LLM_BASE_URL and "
                "LLM_MODEL in .env to ask for it, or use `make report` to rebuild the tables from the recorded answers."
            )
        for attempt in range(6):
            async with self._slots:
                if self.ledger:
                    self.ledger.check()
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
        if self.ledger:
            self.ledger.add(self.model, used)
        if reply.choices[0].finish_reason == "length":
            raise ValueError(f"reply cut off at {max_tokens} tokens")
        text = reply.choices[0].message.content or ""
        if self.replies:
            self.replies.put(key, text, used)
        return text, used

    async def parse(self, system: str, user: str, output: type[T], max_tokens: int = 8192) -> tuple[T, Usage]:
        """Get a reply that validates as the given type, asking once more if it does not."""
        schema = output.model_json_schema()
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
