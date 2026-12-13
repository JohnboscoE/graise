"""The demo: pick a person and a date, see what the record supports and where it comes from.

It calls no LLM. The facts were extracted once and are kept in demo/people.json, so the demo runs
from a clean checkout with only HydraDB. Every date check is a query to HydraDB."""

import argparse
import asyncio
import json
import re
import threading
import time
from dataclasses import asdict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from selfgraph.models import Extraction

from .config import CACHE, RESULTS, ROOT
from .dates import bound
from .graph import connect, facts, set_columns, to_stints
from .verdict import YEAR, verdict

DATA = ROOT / "demo" / "people.json"
SITE = ROOT / "web" / "dist"
NS = "graise-demo"
KIND = "HELD_POSITION"


def export(names: list[str], split: str, model: str, run: str) -> None:
    """Write people already extracted, and both systems' recorded answers about them, to demo/people.json."""
    from .ingest import namespace
    from .load import load

    questions, pages = load(split)
    saved = {}
    for path in (CACHE / f"extract-{namespace(split, model)}").glob("*.json"):
        row = json.loads(path.read_text(encoding="utf-8"))
        saved[pages[row["page"]].name] = row
    answers = {
        c: {r["id"]: r for r in map(json.loads, (RESULTS / run / f"{c}.jsonl").open(encoding="utf-8"))} for c in "AD"
    }
    people = []
    for name in names:
        page = pages[saved[name]["page"]]
        found, columns = to_stints(Extraction.model_validate(saved[name]["facts"]), page)
        asked = [
            {
                "question": q.text,
                "expected": [t for t in q.targets if t],
                "rag": answers["A"][q.id]["prediction"],
                "graise": answers["D"][q.id]["prediction"],
                "rag_correct": bool(answers["A"][q.id]["em"]),
                "graise_correct": bool(answers["D"][q.id]["em"]),
            }
            for q in questions
            if q.page_id == page.id
        ]
        people.append(
            {"name": name, "page": page.id, "text": page.text, "facts": found.model_dump(mode="json"), "columns": columns}
            | {"questions": asked}
        )
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps({"model": model, "people": people}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


class Demo:
    def __init__(self) -> None:
        self.people = json.loads(DATA.read_text(encoding="utf-8"))["people"]
        self.subjects = {p["page"]: p["columns"][0]["subject"] for p in self.people}

    async def open(self) -> None:
        self._context = connect(NS)
        self.graph = await self._context.__aenter__()
        for p in self.people:
            await self.graph.insert.text(p["text"], source_id=p["page"], facts=Extraction.model_validate(p["facts"]))
            await set_columns(self.graph, NS, p["columns"])
        self.listed = await self.list()

    async def list(self) -> list[dict]:
        out = []
        for p in self.people:
            roles = await facts(self.graph, NS, self.subjects[p["page"]], [KIND], None)
            out.append(
                {"id": p["page"], "name": re.sub(r" \(.*\)$", "", p["name"]), "roles": [asdict(r) for r in roles]}
                | {"url": "https://en.wikipedia.org" + p["page"], "questions": p["questions"]}
            )
        return out

    async def check(self, person: str, date: str) -> dict:
        day = bound(date, upper=False)
        if person not in self.subjects or not day or len(date) != 10:
            raise ValueError("give a listed person and a date as YYYY-MM-DD")
        start = time.perf_counter()
        # HydraDB returns only roles that overlap the 12 months up to the date
        found = await facts(self.graph, NS, self.subjects[person], [KIND], (day - YEAR, day))
        seconds = time.perf_counter() - start
        best, roles = verdict(found, day)
        return {"verdict": best, "roles": [asdict(f) | {"status": s} for f, s in roles], "ms": round(seconds * 1000)}


def serve(port: int) -> None:
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()

    def wait(coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=60)

    demo = Demo()
    wait(demo.open())

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, directory=str(SITE), **kwargs)

        def reply(self, code: int, body) -> None:
            data = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            url = urlparse(self.path)
            if not url.path.startswith("/api/"):
                return super().do_GET()
            asked = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                if url.path == "/api/people":
                    return self.reply(200, demo.listed)
                if url.path == "/api/check":
                    return self.reply(200, wait(demo.check(asked.get("person", ""), asked.get("date", ""))))
                return self.reply(404, {"error": "not found"})
            except ValueError as exc:
                return self.reply(400, {"error": str(exc)})

        def log_message(self, *args) -> None:
            pass

    print(f"Graise demo: http://localhost:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--export", nargs="+", metavar="NAME", help="rebuild demo/people.json from saved extractions")
    parser.add_argument("--split", default="dev")
    parser.add_argument("--model", default="qwen3.8-max")
    parser.add_argument("--run", default="pilot/dev30")
    args = parser.parse_args()
    if args.export:
        export(args.export, args.split, args.model, args.run)
    else:
        serve(args.port)
