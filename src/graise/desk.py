"""The screening desk: a list of customers, the documents about them, and a decision the analyst can show an auditor.

The model reads each document once. HydraDB holds the dated posts of every customer in one graph and returns the posts
that had begun by a day for the whole list with one query. Documents, marks and decisions are kept in SQLite."""

import argparse
import asyncio
import datetime
import hashlib
import json
import shutil
import sqlite3
import threading
import time
from dataclasses import dataclass
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from openai import APIError
from selfgraph import SelfGraph
from selfgraph.errors import StoreError
from selfgraph.ids import content_hash, entity_id, source_version_id
from selfgraph.models import EntityInput, Extraction, RelationInput
from selfgraph.stores.hydradb import _sk as internal_id

from .casework import customer_list, customer_page, day_of
from .config import HOME, RESULTS, ROOT
from .dates import Fact
from .graph import connect, set_columns, to_stints
from .ingest import extract
from .llm import LLM, CannotCall, NoKey, Replies
from .load import Page
from .own import evidence

SITE = ROOT / "web" / "dist"
SAMPLES = ROOT / "demo" / "samples.json"
HOSTED = ROOT / "demo" / "hosted.json"
NS = "graise-desk"
LIST = entity_id("List", "customers")
# A council seat is often read as a membership and a state company as an employer, so those are shown to the analyst too.
KINDS = ("HELD_POSITION", "MEMBER_OF", "EMPLOYED_BY")
MAX_TEXT = 60_000  # characters; about 20 pages, a few cents to read
MAX_BODY = 1_000_000
OUTCOMES = ("clear", "keep")
# What SelfGraph stores about a source. It can mark a source as replaced but has no call that deletes one.
SOURCE_NODES = ("Evidence", "SourceVersion", "Source")  # the text itself is in Chunk nodes, linked from the version

TABLES = """
CREATE TABLE IF NOT EXISTS customers (id TEXT PRIMARY KEY, name TEXT NOT NULL, sample INTEGER NOT NULL, added TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, customer TEXT NOT NULL REFERENCES customers ON DELETE CASCADE,
  title TEXT NOT NULL, text TEXT NOT NULL, facts TEXT NOT NULL, unread INTEGER NOT NULL, added TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS marks (post TEXT PRIMARY KEY, customer TEXT NOT NULL REFERENCES customers ON DELETE CASCADE,
  counts INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS decisions (id INTEGER PRIMARY KEY, customer TEXT NOT NULL REFERENCES customers ON DELETE CASCADE,
  made TEXT NOT NULL, outcome TEXT NOT NULL, note TEXT NOT NULL, analyst TEXT NOT NULL, page TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS decisions_of ON decisions (customer);
"""


class Refused(ValueError):
    """The request cannot be carried out. The message is shown to the analyst."""


@dataclass(frozen=True)
class Document(Page):
    """A document about a customer, in the form the engine reads pages."""

    person: str = ""

    @property
    def name(self) -> str:
        return self.person


def one_line(text: str) -> str:
    return " ".join(text.split())


def document(name: str, title: str, text: str) -> Document:
    """The id comes from the content, so the same document cannot be added to a customer twice."""
    key = hashlib.sha256(f"{title}|{text}".encode()).hexdigest()[:12]
    return Document(f"{entity_id('Person', name)}/{key}", (), text, name)


def stints(page: Document, facts: dict) -> tuple[Extraction, list[dict]]:
    return to_stints(Extraction.model_validate(facts), page)


def repeats(fact: Fact, post: Fact) -> bool:
    """Whether a fact only names the employer of a post: "Hull University" next to "lecturer at Hull University"."""
    return (
        (fact.relation, post.relation) == ("EMPLOYED_BY", "HELD_POSITION")
        and (fact.page, fact.start, fact.end) == (post.page, post.start, post.end)
        and fact.value.lower() in post.value.lower()
    )


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


class Records:
    """The analyst's own records. A decision keeps the page it was made on, so later changes do not rewrite it."""

    def __init__(self, path: Path | str) -> None:
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA secure_delete = ON")  # a removed customer's text is overwritten, not only unlisted
        self.db.executescript(TABLES)

    def rows(self, query: str, *values) -> list[dict]:
        return [dict(r) for r in self.db.execute(query, values)]

    def write(self, query: str, *values) -> None:
        with self.db:
            self.db.execute(query, values)

    def seeded(self) -> bool:
        """Whether the sample customers were added before. They are added once, so removed ones do not come back."""
        return bool(self.db.execute("PRAGMA user_version").fetchone()[0])

    def set_seeded(self) -> None:
        self.db.execute("PRAGMA user_version = 1")

    def customers(self) -> list[str]:
        return [r["id"] for r in self.rows("SELECT id FROM customers")]

    def name(self, customer: str) -> str:
        found = self.rows("SELECT name FROM customers WHERE id = ?", customer)
        if not found:
            raise Refused("This customer is not on the list.")
        return found[0]["name"]

    def marks(self, customer: str) -> dict[str, bool]:
        return {r["post"]: bool(r["counts"]) for r in self.rows("SELECT * FROM marks WHERE customer = ?", customer)}

    def decisions(self, customer: str, most: int = -1) -> list[dict]:
        """Newest first. Each holds a whole page, so the list asks for one; -1 is all of them."""
        found = self.rows("SELECT * FROM decisions WHERE customer = ? ORDER BY id DESC LIMIT ?", customer, most)
        return [r | {"page": json.loads(r["page"])} for r in found]


async def ask(graph: SelfGraph, query: str, params: dict) -> list[dict]:
    """Read from HydraDB. A connection lost while the desk was idle is only noticed when used, so try twice."""
    try:
        return [dict(r) for r in (await graph.run_cypher(query, params)).rows]
    except StoreError:
        return [dict(r) for r in (await graph.run_cypher(query, params)).rows]


async def enlist(graph: SelfGraph, names: list[str]) -> None:
    """Link customers to the list's own node."""
    people = [EntityInput(type="Person", name=name) for name in names]
    links = [
        RelationInput(id=f"relation:lists-{id}", from_entity=LIST, type="LISTS", to_entity=id)
        for id in (entity_id("Person", name) for name in names)
    ]
    if links:
        await graph.insert.facts(Extraction(entities=[EntityInput(type="List", name="customers"), *people], relations=links))


async def listed(graph: SelfGraph, ns: str) -> set[str]:
    query = "MATCH (l {id: $list})-[m:RELATES]->(a) WHERE m.ns = $ns AND m.is_current = true AND m.etype = 'LISTS' RETURN a.sid AS id"
    return {r["id"] for r in await ask(graph, query, {"list": internal_id(ns, LIST), "ns": ns})}


async def posts_of(graph: SelfGraph, ns: str, customers: list[str], day: int | None = None) -> dict[str, list[Fact]]:
    """The posts of one customer, or of the whole list with one query: from the list to its customers to their posts.

    Starting from one node keeps HydraDB from scanning the whole graph. With a day, it leaves out posts that begin later."""
    found: dict[str, list[Fact]] = {c: [] for c in customers}
    if not customers:
        return found
    params: dict = {"ns": ns, "kinds": list(KINDS)}
    if len(customers) == 1:
        path = "MATCH (a {id: $who})-[r:RELATES]->(b) WHERE "
        params["who"] = internal_id(ns, customers[0])
    else:
        path = "MATCH (l {id: $list})-[m:RELATES]->(a)-[r:RELATES]->(b) WHERE m.etype = 'LISTS' AND m.is_current = true AND "
        params["list"] = internal_id(ns, LIST)
    if day:
        params["day"] = day
    rows = await ask(
        graph,
        f"{path}r.ns = $ns AND r.is_current = true AND r.etype IN $kinds {'AND r.g_low <= $day ' if day else ''}"
        "RETURN a.sid AS who, r.sid AS id, r.etype AS kind, r.g_value AS value, r.g_start AS start, r.g_end AS end_, "
        "r.g_low AS low, r.g_high AS high, r.g_source AS source, r.g_page AS page",
        params,
    )
    for r in rows:
        if r["who"] in found:
            fact = Fact(r["id"], r["kind"], r["value"], r["start"], r["end_"], r["low"], r["high"], r["source"], r["page"])
            found[r["who"]].append(fact)
    return {c: sorted(f, key=lambda f: (f.low, f.high, f.value, f.page)) for c, f in found.items()}


async def forget(graph: SelfGraph, ns: str, page: Document, relations: list[str]) -> None:
    """Delete a document, its text and its facts from HydraDB."""
    if relations:
        await graph.relations.delete_many(relations)
    version = source_version_id(page.id, content_hash(page.text.encode()))
    query = "MATCH (v {id: $version})-[h:RELATES]->(c) WHERE h.ns = $ns AND h.etype = 'HAS_CHUNK' RETURN c.sid AS id"
    chunks = await ask(graph, query, {"version": internal_id(ns, version), "ns": ns})
    await graph.store.delete_nodes(ns, "Chunk", [c["id"] for c in chunks])
    for label in SOURCE_NODES:
        await graph.store.delete_nodes_by(ns, label, equals={"source_id": page.id})


class Desk:
    def __init__(self, graph: SelfGraph, records: Records, llm: LLM, folder: Path, ns: str = NS) -> None:
        self.graph, self.records, self.llm, self.ns = graph, records, llm, ns
        self.reading = folder / "reading"  # replies already paid for, kept only until their document is stored
        self.writing = asyncio.Lock()
        self._reset_replies()

    async def open(self) -> None:
        if not self.records.seeded():  # if this was cut short before, what is already there is left as it is
            for c in json.loads(SAMPLES.read_text(encoding="utf-8"))["customers"]:
                self._list_customer(c["name"], sample=True)
                for d in c["documents"]:
                    self._list_document(document(c["name"], d["title"], d["text"]), d["title"], d["facts"], 0)
            self.records.set_seeded()
        missing = set(self.records.customers()) - await listed(self.graph, self.ns)
        await enlist(self.graph, [self.records.name(c) for c in sorted(missing)])
        # Facts missing from HydraDB are put back: those of the samples, and all of them if its store was emptied.
        stored = {f.id for facts in (await posts_of(self.graph, self.ns, self.records.customers())).values() for f in facts}
        for d in self.records.rows("SELECT * FROM documents"):
            page, facts = self._page(d), json.loads(d["facts"])
            posts = {r.id for r in stints(page, facts)[0].relations if r.type in KINDS}
            if not posts <= stored:
                await self._store(page, facts)

    async def overview(self, date: str) -> dict:
        day, start = day_of(date), time.perf_counter()
        posts = await posts_of(self.graph, self.ns, self.records.customers(), day)
        ms = round((time.perf_counter() - start) * 1000)
        rows = customer_list([customer_page(self._about(c, f), self.records.marks(c), date) for c, f in posts.items()])
        for row in rows:
            made = self.records.decisions(row["id"], most=1)
            row["decision"] = self._summary(made[0], row["fingerprint"]) if made else None
        return {"customers": rows, "ms": ms, "saved": False, "date": date}

    async def customer(self, id: str, date: str) -> dict:
        self.records.name(id)
        start = time.perf_counter()
        facts = (await posts_of(self.graph, self.ns, [id]))[id]
        ms = round((time.perf_counter() - start) * 1000)
        page = customer_page(self._about(id, facts), self.records.marks(id), date)
        decisions = [self._summary(d, page["fingerprint"]) | {"page": d["page"]} for d in self.records.decisions(id)]
        return page | {"decisions": decisions, "ms": ms, "saved": False}

    async def add_customer(self, name: str, title: str, text: str) -> dict:
        name = one_line(name)
        if not any(ch.isalpha() for ch in name) or len(name) > 120:
            raise Refused("Give the customer's name, in at most 120 characters.")
        if (id := entity_id("Person", name)) in self.records.customers():
            raise Refused(
                f"{self.records.name(id)} is already on the list. Open that customer to add a document. If this is "
                f"someone else with the same name, add something that tells them apart, such as “{name} (1962)”."
            )
        return await self._read(name, title, text)

    async def add_document(self, customer: str, title: str, text: str) -> dict:
        return await self._read(self.records.name(customer), title, text)

    async def _read(self, name: str, title: str, text: str) -> dict:
        title, text = one_line(title), one_line(text)
        if not title or len(title) > 160:
            raise Refused("Say where the document comes from, in at most 160 characters.")
        if not text:
            raise Refused("Paste the text of the document.")
        if len(text) > MAX_TEXT:
            raise Refused(
                f"The document has {len(text):,} characters and the limit is {MAX_TEXT:,}. "
                "Paste only the part about this person."
            )
        page = document(name, title, text)
        customer = entity_id("Person", name)
        async with self.writing:
            if self.records.rows("SELECT 1 FROM documents WHERE id = ?", page.id):
                raise Refused("This document is already there.")
            self.reading.mkdir(parents=True, exist_ok=True)
            try:
                got = await extract(page, self.llm, self.reading)
            except NoKey:
                raise Refused(
                    "Graise needs a language model to read a new document, and no key is set. Copy .env.example to "
                    ".env, fill in the LLM_ values and start Graise again."
                ) from None
            except (CannotCall, APIError) as exc:
                raise Refused(f"The language model did not read the document: {exc}") from None
            facts = got.facts.model_dump(mode="json")
            await self._store(page, facts)
            if customer not in self.records.customers():
                await enlist(self.graph, [name])
                self._list_customer(name)
            self._list_document(page, title, facts, len(got.failed))
            shutil.rmtree(self.reading, ignore_errors=True)
            self._reset_replies()
        posts = sum(r.type in KINDS for r in stints(page, facts)[0].relations)
        return {"customer": customer, "posts": posts, "unread": len(got.failed)}

    async def mark(self, customer: str, post: str, counts: bool | None) -> None:
        self.records.name(customer)
        if post not in {f.id for f in (await posts_of(self.graph, self.ns, [customer]))[customer]}:
            raise Refused("This post is no longer there. Reload the page.")
        if counts is None:
            self.records.write("DELETE FROM marks WHERE post = ?", post)
        else:
            self.records.write("INSERT OR REPLACE INTO marks VALUES (?, ?, ?)", post, customer, int(counts))

    async def decide(self, customer: str, date: str, outcome: str, note: str, analyst: str) -> None:
        note, analyst = note.strip(), one_line(analyst)
        if outcome not in OUTCOMES:
            raise Refused("Choose to clear the match or to keep the extra checks.")
        if not note or not analyst or len(note) > 4000 or len(analyst) > 120:
            raise Refused("Give your reason, in at most 4,000 characters, and your name.")
        page = await self.customer(customer, date)
        if page["to_mark"]:
            raise Refused("First mark whether each post that matters on this day counts as public office.")
        page = {k: v for k, v in page.items() if k not in ("decisions", "ms", "saved")}
        page["documents"] = [{k: v for k, v in d.items() if k != "text"} for d in page["documents"]]
        self.records.write(
            "INSERT INTO decisions (customer, made, outcome, note, analyst, page) VALUES (?, ?, ?, ?, ?, ?)",
            *(customer, now(), outcome, note, analyst, json.dumps(page, ensure_ascii=False)),
        )

    async def remove_document(self, customer: str, document: str) -> None:
        async with self.writing:
            found = self.records.rows("SELECT * FROM documents WHERE id = ? AND customer = ?", document, customer)
            if not found:
                raise Refused("This document is no longer there. Reload the page.")
            await self._remove(found[0])

    async def remove_customer(self, customer: str) -> None:
        name = self.records.name(customer)
        async with self.writing:
            for d in self.records.rows("SELECT * FROM documents WHERE customer = ?", customer):
                await self._remove(d)
            # a document without posts about a person is stored under "Subject"
            await self.graph.entities.delete_many([entity_id(kind, name) for kind in ("Person", "Subject")])
            self.records.write("DELETE FROM customers WHERE id = ?", customer)

    def _reset_replies(self) -> None:
        self.llm.replies = Replies(self.reading / "replies.jsonl", sorted(RESULTS.glob("*/replies.jsonl")))

    def _page(self, row: dict) -> Document:
        return Document(row["id"], (), row["text"], self.records.name(row["customer"]))

    def _list_customer(self, name: str, sample: bool = False) -> None:
        self.records.write("INSERT OR IGNORE INTO customers VALUES (?, ?, ?, ?)", entity_id("Person", name), name, int(sample), now())

    def _list_document(self, page: Document, title: str, facts: dict, unread: int) -> None:
        values = page.id, entity_id("Person", page.name), title, page.text, json.dumps(facts, ensure_ascii=False), unread, now()
        self.records.write("INSERT OR IGNORE INTO documents VALUES (?, ?, ?, ?, ?, ?, ?)", *values)

    async def _store(self, page: Document, facts: dict) -> None:
        found, columns = stints(page, facts)
        if columns:
            await self.graph.insert.text(page.text, source_id=page.id, facts=found)
            await set_columns(self.graph, self.ns, columns)

    async def _remove(self, row: dict) -> None:
        relations = [c["sid"] for c in stints(self._page(row), json.loads(row["facts"]))[1]]
        await forget(self.graph, self.ns, self._page(row), relations)
        for relation in relations:
            self.records.write("DELETE FROM marks WHERE post = ?", relation)
        self.records.write("DELETE FROM documents WHERE id = ?", row["id"])

    def _about(self, customer: str, facts: list[Fact]) -> dict:
        """A customer with documents and posts, in the form the online copy keeps them."""
        [about] = self.records.rows("SELECT id, name, sample FROM customers WHERE id = ?", customer)
        documents = self.records.rows(
            "SELECT id, title, text, unread, added FROM documents WHERE customer = ? ORDER BY added, rowid", customer
        )
        texts, posts = {d["id"]: d["text"] for d in documents}, []
        for f in facts:
            if f.page in texts and not any(repeats(f, post) for post in facts):
                sentence, dated = evidence(f, texts[f.page])
                posts.append(
                    {"id": f.id, "kind": f.relation, "value": f.value, "start": f.start, "end": f.end, "low": f.low, "high": f.high}
                    | {"quote": sentence, "dated": dated, "document": f.page}
                )
        return about | {"sample": bool(about["sample"]), "documents": documents, "posts": posts}

    @staticmethod
    def _summary(decision: dict, fingerprint: str) -> dict:
        return {k: decision[k] for k in ("id", "made", "outcome", "note", "analyst")} | {
            "date": decision["page"]["date"],
            "stale": decision["page"]["fingerprint"] != fingerprint,
        }


def handler(desk: Desk, wait):
    reads = {"desk": (desk.overview, ("date",)), "customer": (desk.customer, ("id", "date"))}
    writes = {
        "add-customer": (desk.add_customer, {"name": str, "title": str, "text": str}),
        "add-document": (desk.add_document, {"customer": str, "title": str, "text": str}),
        "mark": (desk.mark, {"customer": str, "post": str, "counts": (bool, type(None))}),
        "decide": (desk.decide, {"customer": str, "date": str, "outcome": str, "note": str, "analyst": str}),
        "remove-document": (desk.remove_document, {"customer": str, "document": str}),
        "remove-customer": (desk.remove_customer, {"customer": str}),
    }

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, directory=str(SITE), **kwargs)

        def reply(self, code: int, body) -> None:
            data = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def refuse(self, code: int, error: str) -> None:
            self.close_connection = True  # what is left of the request is not read
            self.reply(code, {"error": error})

        def local(self) -> bool:
            """Another site open in the same browser must not reach the customers by pointing its own name here."""
            return (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("localhost", "127.0.0.1")

        def answer(self, work) -> None:
            try:
                self.reply(200, wait(work()) or {})
            except ValueError as exc:
                self.reply(400, {"error": str(exc)})
            except Exception as exc:
                print(f"{type(exc).__name__}: {exc}", flush=True)
                self.reply(500, {"error": "That did not work. The terminal that runs Graise shows why."})

        def do_GET(self) -> None:
            url = urlparse(self.path)
            if not url.path.startswith("/api/"):
                return super().do_GET()
            call, names = reads.get(url.path.removeprefix("/api/"), (None, ()))
            if not call or not self.local():
                return self.refuse(404 if self.local() else 403, "Not found.")
            asked = {k: v[0] for k, v in parse_qs(url.query).items()}
            self.answer(lambda: call(*(asked.get(n, "") for n in names)))

        def do_POST(self) -> None:
            # A page of another site can only send JSON here if this server agrees first, and it never does.
            if not self.local() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.refuse(403, "Not allowed.")
            call, fields = writes.get(urlparse(self.path).path.removeprefix("/api/"), (None, {}))
            if not call:
                return self.refuse(404, "Not found.")
            size = int(self.headers.get("Content-Length") or 0)
            if size > MAX_BODY:
                return self.refuse(413, "The document is too long.")
            try:
                body = json.loads(self.rfile.read(size))
                values = {name: body[name] for name in fields}
            except (ValueError, KeyError, TypeError):
                return self.refuse(400, "The request was not understood.")
            if not all(isinstance(values[name], kind) for name, kind in fields.items()):
                return self.refuse(400, "The request was not understood.")
            self.answer(lambda: call(**values))

        def log_message(self, *args) -> None:
            pass

    return Handler


def serve(port: int) -> None:
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()

    def wait(coroutine):
        # a long document takes several calls to the model
        return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=600)

    connection = connect(NS)  # kept in this function: Python would close it as soon as nothing refers to it

    async def start() -> Desk:
        folder = HOME / "desk"
        folder.mkdir(parents=True, exist_ok=True)
        desk = Desk(await connection.__aenter__(), Records(folder / "desk.db"), LLM.from_env(), folder)
        await desk.open()
        return desk

    desk = wait(start())
    print(f"Graise: http://localhost:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), handler(desk, wait)).serve_forever()


async def rebuild(folder: Path) -> None:
    """Read the sample documents that have no facts yet, and save the list as HydraDB returns it, for the online copy."""
    folder.mkdir(parents=True, exist_ok=True)
    data, llm = json.loads(SAMPLES.read_text(encoding="utf-8")), LLM.from_env()
    for c in data["customers"]:
        for d in c["documents"]:
            if "facts" not in d:
                got = await extract(document(c["name"], d["title"], d["text"]), llm, folder)
                if got.failed:
                    raise SystemExit(f"{d['title']}: {got.failed}")
                d["facts"] = got.facts.model_dump(mode="json")
                data["model"] = llm.model
    SAMPLES.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    ns = f"{NS}-samples"
    async with connect(ns) as graph:
        desk = Desk(graph, Records(":memory:"), llm, folder, ns)
        await desk.open()
        posts = await posts_of(graph, ns, desk.records.customers())
        customers = [desk._about(c, facts) for c, facts in posts.items()]
    HOSTED.write_text(json.dumps(customers, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(customers)} sample customers, {sum(len(c['posts']) for c in customers)} posts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--samples", action="store_true", help="rebuild the sample customers and the online copy's data")
    args = parser.parse_args()
    if args.samples:
        asyncio.run(rebuild(HOME / "desk-samples"))
    else:
        serve(args.port)
