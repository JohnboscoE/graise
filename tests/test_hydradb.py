"""What the desk asks of HydraDB itself. Skipped when no node is running (`make db-start`)."""

import asyncio
import json
import uuid

import pytest

from graise.desk import SAMPLES, Desk, Records, posts_of
from graise.graph import address, connect
from graise.llm import LLM

DAY = "2026-12-14"


def node_runs() -> bool:
    from neo4j import GraphDatabase

    try:
        url, token = address()
        with GraphDatabase.driver(url, auth=("neo4j", token)) as driver:
            driver.verify_connectivity()
        return True
    except (Exception, SystemExit):
        return False


pytestmark = pytest.mark.skipif(not node_runs(), reason="no HydraDB is running")


def test_the_list_survives_a_round_trip_and_removal_deletes_the_text(tmp_path):
    ns = f"graise-test-{uuid.uuid4().hex[:8]}"

    async def count(graph, label):
        return len((await graph.run_cypher(f"MATCH (n:{label}) WHERE n.ns = $ns RETURN n.sid AS id", {"ns": ns})).rows)

    async def steps():
        async with connect(ns) as graph:
            desk = Desk(graph, Records(":memory:"), LLM(model="none", client=None), tmp_path, ns)
            await desk.open()
            rows = {r["name"]: r for r in (await desk.overview(DAY))["customers"]}
            assert rows["Viktor Halden"]["why"] == "disputed" and rows["Ines Valcourt"]["standing"] == "in_office"
            # one query for the list gives the same posts as one query per customer
            together = await posts_of(graph, ns, desk.records.customers())
            assert together == {c: (await posts_of(graph, ns, [c]))[c] for c in together} and any(together.values())
            early = {r["name"]: r for r in (await desk.overview("2010-01-01"))["customers"]}
            assert early["Ines Valcourt"]["posts"] == [] and early["Pilar Sorensen"]["standing"] == "in_office"
            assert await count(graph, "Chunk") >= 8
            for customer in desk.records.customers():
                await desk.remove_customer(customer)
            assert [await count(graph, label) for label in ("Chunk", "Source", "SourceVersion", "Evidence")] == [0] * 4
            people = await graph.run_cypher("MATCH (n:Entity) WHERE n.ns = $ns AND n.type = 'Person' RETURN n.sid AS id", {"ns": ns})
            assert people.rows == []
            await graph.store.delete_nodes_by(ns, "Entity", equals={})

    assert json.loads(SAMPLES.read_text(encoding="utf-8"))["customers"]
    asyncio.run(steps())
