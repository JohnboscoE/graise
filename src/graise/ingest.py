"""Turn pages into dated facts: SelfGraph extracts them with the LLM, HydraDB stores them."""

import argparse
import asyncio
import hashlib
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from openai import APIError
from selfgraph import LLMExtractor
from selfgraph.extraction import extractor as selfgraph_extractor
from selfgraph.extraction.chunking import chunk_text
from selfgraph.models import Extraction, ExtractionInstructions, ExtractionPrompts, ParsedDocument, PromptTemplate

from .config import CACHE, FRESH, RESULTS
from .graph import RELATIONS, SUBJECT, connect, set_columns, to_stints
from .llm import LLM, CannotCall, Usage, read_rows
from .load import Page, load, sample_pages

SYSTEM = f"""Extract every dated fact about the subject of an encyclopedia page from a passage of it.
Skip facts without a date. Never guess a date.

Each fact is a relation from "{SUBJECT}" (the page's subject, whatever the passage calls it) to the other side:
- type: one of the listed types.
- to_entity: short name of the other side, at most 6 words.
- properties: one entry per period the fact held. Key "start/end", value the complete name of the other side,
  copied exactly from the passage, without dates.
start and end are YYYY, YYYY-MM or YYYY-MM-DD, or ".." if not stated: "joined in 1999" is 1999/.., "chair in 1999"
is 1999/1999. If one post, team, owner or employer follows another, the first ends when the next starts.

"Lee was elected MP for Northfield in May 1997 and left in 2001 to teach at Hull University ." gives
{{"relations":[{{"from_entity":"{SUBJECT}","type":"HELD_POSITION","to_entity":"MP for Northfield","properties":{{"1997-05/2001":"MP for Northfield"}}}},{{"from_entity":"{SUBJECT}","type":"EMPLOYED_BY","to_entity":"Hull University","properties":{{"2001/..":"Hull University"}}}}]}}

Compact JSON only, without event_time. No dated facts: {{"relations":[]}}."""

USER = '{instructions}\n\nPassage:\n"""\n{text}\n"""'
CATALOG = "Types:\n" + "\n".join(f"- {kind}: {covers}" for kind, (_, covers) in RELATIONS.items())
CHUNK_TOKENS = 2048
VERSION = hashlib.sha256(f"{SYSTEM}{USER}{CATALOG}{CHUNK_TOKENS}".encode()).hexdigest()[:8]
PROMPTS = ExtractionPrompts(relations=PromptTemplate(system=SYSTEM, user=USER, version=VERSION))
# One call per chunk. The other passes look for things Graise does not use.
# SelfGraph 0.3.0 fixes extraction chunks at 512 tokens and has no setting for it. The prompt is
# repeated for each chunk, so small chunks spend most of the money on the prompt.
selfgraph_extractor.chunk_by = lambda text, chunking: chunk_text(text, max_tokens=CHUNK_TOKENS)
TASKS = {kind: {"enabled": False} for kind in ("entities", "preferences", "decisions")}


def namespace(split: str, model: str) -> str:
    """A changed prompt or model gets its own graph, so old facts never mix with new ones."""
    fresh = f"-fresh-{FRESH}" if FRESH else ""
    return f"graise-{split}-{re.sub(r'[^a-z0-9]+', '-', model.lower())}-{VERSION}{fresh}"


@dataclass
class Extracted:
    facts: Extraction
    usage: Usage
    failed: list[str]  # chunks whose reply stayed unusable


class Client:
    """SelfGraph turns a failed call into a warning; remember the failures that must stop the run."""

    def __init__(self, llm: LLM) -> None:
        self.llm, self.concurrency, self.fatal = llm, llm.concurrency, None

    async def generate(self, *, system, user, output):
        try:
            return await self.llm.generate(system=system, user=user, output=output)
        except (CannotCall, APIError) as exc:
            self.fatal = exc
            raise


def published(ns: str) -> dict[str, dict]:
    """Extractions that come with the repository, by page. Only those made with this prompt and model."""
    files = [] if FRESH else sorted(RESULTS.glob("*/extracted.jsonl"))
    return {row["page"]: row for file in files for row in read_rows(file) if row["namespace"] == ns}


async def extract(page: Page, llm: LLM, folder: Path, known: dict[str, dict] | None = None) -> Extracted:
    """Extract a page once. The result is kept on disk, because every call costs money."""
    path = folder / f"{hashlib.sha256(page.id.encode()).hexdigest()[:20]}.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else (known or {}).get(page.id)
    if saved:
        return Extracted(Extraction.model_validate(saved["facts"]), Usage(**saved["usage"]), saved["failed"])
    client = Client(llm.fork())
    instructions = ExtractionInstructions(relations=f"Page: {page.name}\n\n{CATALOG}")
    extractor = LLMExtractor(client, prompts=PROMPTS, instructions=instructions, llm_tasks=TASKS, source_id=page.id)
    try:
        facts = await extractor.extract(ParsedDocument(text=page.text, media_type="text/plain", metadata={}))
    except Exception:
        if client.fatal:
            raise client.fatal
        raise
    if client.fatal:
        raise client.fatal
    failed = [w.message for w in extractor.pop_warnings() if "extraction failed on chunk" in w.message]
    saved = {"page": page.id, "facts": facts.model_dump(mode="json"), "usage": asdict(client.llm.usage), "failed": failed}
    partial = path.with_suffix(".tmp")
    partial.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    partial.replace(path)
    return Extracted(facts, client.llm.usage, failed)


async def ingest(split: str, pages: dict[str, Page], llm: LLM) -> tuple[dict, list[dict]]:
    """Extract and store the pages. Returns what it took, for the report, and the extractions, to publish."""
    ns = namespace(split, llm.model)
    folder = CACHE / f"extract-{ns}"
    folder.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    known = published(ns)
    results = await asyncio.gather(*(extract(page, llm, folder, known) for page in pages.values()))
    extract_seconds, start = time.perf_counter() - start, time.perf_counter()
    usage, count = Usage(), 0
    async with connect(ns) as graph:
        for page, got in zip(pages.values(), results):
            facts, columns = to_stints(got.facts, page)
            await graph.insert.text(page.text, source_id=page.id, facts=facts)
            await set_columns(graph, ns, columns)
            usage.add(got.usage)
            count += len(columns)
    rows = [
        {"namespace": ns, "page": page.id, "facts": got.facts.model_dump(mode="json"), "usage": asdict(got.usage)}
        | {"failed": got.failed}
        for page, got in zip(pages.values(), results)
    ]
    report = {
        "split": split,
        "model": llm.model,
        "namespace": ns,
        "pages": len(pages),
        "facts": count,
        "failed_chunks": sum(len(r.failed) for r in results),
        "usage": asdict(usage),
        "extract_wall_seconds": round(extract_seconds, 1),  # near zero when every page was cached
        "write_seconds": round(time.perf_counter() - start, 1),
    }
    return report, rows


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--pages", type=int, help="size of the fixed page sample; all pages if left out")
    parser.add_argument("--offices", type=int, default=0, help="pages about political offices to add to the sample")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()
    _, pages = sample_pages(*load(args.split), args.pages, args.offices)
    try:
        report, rows = await ingest(args.split, pages, LLM.from_env(args.workers))
    except CannotCall as exc:
        raise SystemExit(str(exc))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "ingest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (args.out / "extracted.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
