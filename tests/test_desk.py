"""The desk's records and its server. What HydraDB does is replaced by a stand-in that keeps the same columns."""

import asyncio
import http.client
import json
import threading
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from graise import desk as module
from graise.config import RESULTS
from graise.dates import Fact
from graise.desk import Desk, Records, Refused, handler, repeats
from graise.llm import LLM
from graise.own import EXAMPLE

DAY = "2015-03-10"
PATH, NAME, _ = EXAMPLE  # its reply from the model is saved, so reading it needs no key
TEXT = PATH.read_text(encoding="utf-8")
ID = "person:mara-ellison"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    stored, deleted = {}, []

    async def set_columns(graph, ns, columns):
        stored.update({c["sid"]: c for c in columns})

    async def posts_of(graph, ns, customers, day=None):
        kept = [c for c in stored.values() if c["sid"] in kinds and (not day or c["low"] <= day)]
        return {
            who: [
                Fact(c["sid"], kinds[c["sid"]], c["value"], c["start"], c["end"], c["low"], c["high"], c["source"], c["page"])
                for c in kept
                if c["subject"] == who
            ]
            for who in customers
        }

    async def text(text, source_id, facts):
        kinds.update({r.id: r.type for r in facts.relations if r.type in module.KINDS})

    async def forget(graph, ns, page, relations):
        deleted.append(page.id)
        for r in relations:
            stored.pop(r, None)

    async def delete_many(ids):
        deleted.extend(ids)

    async def facts(extraction):
        on_list.update(r.to_entity for r in extraction.relations)

    async def listed(graph, ns):
        return on_list

    kinds, on_list = {}, set()
    monkeypatch.setattr(module, "set_columns", set_columns)
    monkeypatch.setattr(module, "posts_of", posts_of)
    monkeypatch.setattr(module, "forget", forget)
    monkeypatch.setattr(module, "listed", listed)
    graph = SimpleNamespace(insert=SimpleNamespace(text=text, facts=facts), entities=SimpleNamespace(delete_many=delete_many))
    made = Desk(graph, Records(":memory:"), LLM(model="qwen3.8-max", client=None), tmp_path)
    made.stored, made.deleted = stored, deleted
    return made


def run(coroutine):
    return asyncio.run(coroutine)


def add(desk):
    run(desk.add_customer(NAME, "Example", TEXT))
    return run(desk.customer(ID, DAY))


def test_a_new_customer_is_read_marked_and_decided(desk):
    page = add(desk)
    assert page["standing"] == "in_office"
    with pytest.raises(Refused, match="First mark"):
        run(desk.decide(ID, DAY, "keep", "Minister", "A. Analyst"))
    for post in page["to_mark"]:
        run(desk.mark(ID, post, True))
    run(desk.decide(ID, DAY, "keep", "Minister", "A. Analyst"))
    [row] = run(desk.overview(DAY))["customers"]
    assert (row["decision"]["outcome"], row["decision"]["stale"], row["to_mark"]) == ("keep", False, 0)
    run(desk.mark(ID, page["to_mark"][0], False))
    after = run(desk.customer(ID, DAY))
    assert after["decisions"][0]["stale"] is True
    assert after["decisions"][0]["page"]["standing"] == "in_office"  # the case file still shows what was decided on


def test_the_same_person_or_document_is_not_added_twice(desk):
    add(desk)
    with pytest.raises(Refused, match="already on the list"):
        run(desk.add_customer("Mara  Ellison", "Other", "Other text"))
    with pytest.raises(Refused, match="already there"):
        run(desk.add_document(ID, "Example", TEXT))


def test_without_a_key_nothing_is_added_and_the_message_says_what_to_do(desk):
    with pytest.raises(Refused, match=".env.example"):
        run(desk.add_customer("Ann New", "Register", "Ann New was mayor from 2001 to 2004."))
    assert desk.records.customers() == [] and desk.stored == {}


@pytest.mark.parametrize("name, title, text", [("", "a", "b"), ("123", "a", "b"), ("Ann", "", "b"), ("Ann", "a", " "), ("Ann", "a", "x" * 60_001)])
def test_incomplete_input_is_refused(desk, name, title, text):
    with pytest.raises(Refused):
        run(desk.add_customer(name, title, text))


def test_removing_a_customer_leaves_nothing_behind(desk, tmp_path):
    page = add(desk)
    for post in page["to_mark"]:
        run(desk.mark(ID, post, True))
    run(desk.decide(ID, DAY, "keep", "Minister", "A. Analyst"))
    run(desk.remove_customer(ID))
    assert desk.stored == {} and {page["documents"][0]["id"], ID} <= set(desk.deleted)
    for table in ("customers", "documents", "marks", "decisions"):
        assert desk.records.rows(f"SELECT * FROM {table}") == []
    assert not list(tmp_path.rglob("*.json*"))  # the model's reply is not kept either


def test_the_samples_come_once_and_lost_facts_are_put_back(desk):
    run(desk.open())
    assert len(desk.records.customers()) == 7
    desk.stored.clear()
    run(desk.open())
    assert len(run(desk.overview("2026-12-14"))["customers"]) == 7 and desk.stored
    run(desk.remove_customer("person:owen-pratt"))
    run(desk.open())
    assert len(desk.records.customers()) == 6


@pytest.mark.parametrize("stop_at", [0, 3, 7])  # before the first document, between customers, at the last one
def test_a_first_start_that_was_cut_short_is_finished_by_the_next(desk, monkeypatch, stop_at):
    keep, done = desk._list_document, []

    def cut_short(*args):
        if len(done) == stop_at:
            raise KeyboardInterrupt
        done.append(args)
        keep(*args)

    with monkeypatch.context() as cut:
        cut.setattr(desk, "_list_document", cut_short)
        with pytest.raises(KeyboardInterrupt):
            run(desk.open())
    assert 0 < len(desk.records.customers()) <= 7 and not desk.records.seeded()
    run(desk.open())
    assert len(run(desk.overview("2026-12-14"))["customers"]) == 7
    assert len(desk.records.rows("SELECT id FROM documents")) == 8


def test_the_list_shows_the_newest_decision_and_the_customer_all_of_them(desk):
    page = add(desk)
    for post in page["to_mark"]:
        run(desk.mark(ID, post, True))
    for outcome in ("keep", "clear"):
        run(desk.decide(ID, DAY, outcome, "Reason", "A. Analyst"))
    assert run(desk.overview(DAY))["customers"][0]["decision"]["outcome"] == "clear"
    assert [d["outcome"] for d in run(desk.customer(ID, DAY))["decisions"]] == ["clear", "keep"]


def test_an_employer_that_a_post_already_names_is_not_shown_twice():
    def fact(kind, value, end="2017"):
        return Fact(value, kind, value, "2011", end, 20110101, 20171231, "", "a")

    post = fact("HELD_POSITION", "deputy head teacher of Lowmoor Academy")
    assert repeats(fact("EMPLOYED_BY", "Lowmoor Academy"), post)
    assert not repeats(fact("EMPLOYED_BY", "Lowmoor Academy", "2018"), post)
    assert not repeats(fact("MEMBER_OF", "Lowmoor Academy"), post)


@pytest.fixture
def ask(desk):
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()

    def wait(coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=10)

    async def records():  # SQLite wants to be used by the thread that opened it, which is the loop's, as in serve()
        return Records(":memory:")

    desk.records = wait(records())
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(desk, wait))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, path, body=None, **headers):
        link = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        link.request(method, path, body, {k.replace("_", "-"): v for k, v in headers.items()})
        reply = link.getresponse()
        return reply.status, reply.read().decode()

    yield ask
    server.shutdown()


def test_another_site_cannot_read_or_write(ask):
    path = f"/api/desk?date={DAY}"
    assert ask("GET", path, Host="evil.example")[0] == 403
    body = json.dumps({"customer": ID})
    assert ask("POST", "/api/remove-customer", body, Content_Type="text/plain")[0] == 403
    assert ask("POST", "/api/remove-customer", body, Content_Type="application/json", Host="evil.example")[0] == 403


def test_requests_that_make_no_sense_are_refused(ask):
    send = {"Content_Type": "application/json"}
    assert ask("GET", "/api/desk?date=soon")[0] == 400
    assert ask("GET", "/api/nothing")[0] == 404
    assert ask("POST", "/api/mark", "{}", **send)[0] == 400
    assert ask("POST", "/api/mark", json.dumps({"customer": ID, "post": "x", "counts": "yes"}), **send)[0] == 400
    status, reply = ask("POST", "/api/remove-customer", json.dumps({"customer": "nobody"}), **send)
    assert status == 400 and "not on the list" in reply


def test_the_example_reply_is_published():
    assert (RESULTS / "example" / "replies.jsonl").exists()
