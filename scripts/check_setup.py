"""Check the environment: HydraDB is new enough and SelfGraph can write to and read from it."""

import asyncio
import os
import sys
from importlib.metadata import version
from pathlib import Path

from neo4j import GraphDatabase
from selfgraph import HydraDBStore, SelfGraph

MIN_HYDRADB = (0, 5, 0)
NAMESPACE = "graise-setup-check"


def settings() -> tuple[str, str]:
    url = os.environ.get("HYDRADB_URL") or "bolt://127.0.0.1:7687"
    token = os.environ.get("HYDRADB_TOKEN")
    if not token:
        home = Path(os.environ.get("GRAISE_HOME") or Path.home() / ".graise")
        token = (home / "hydradb" / "auth-token").read_text().strip()
    return url, token


def check_version(url: str, token: str) -> str:
    with GraphDatabase.driver(url, auth=("neo4j", token)) as driver:
        agent = driver.get_server_info().agent
    number = agent.rsplit("/", 1)[-1].lstrip("v").split("-")[0]
    if tuple(int(p) for p in number.split(".")) < MIN_HYDRADB:
        sys.exit(f"HydraDB 0.5.0 or newer is required, found {agent}")
    return agent


async def check_round_trip(url: str, token: str) -> None:
    facts = {
        "entities": [
            {"id": "person:test", "type": "Person", "name": "Test Person"},
            {"id": "position:mp", "type": "Position", "name": "Member of Parliament"},
        ],
        "relations": [
            {
                "from_entity": "person:test",
                "type": "HELD_POSITION",
                "to_entity": "position:mp",
                "properties": {"start": "1997-05", "end": "2009-06"},
            }
        ],
    }
    async with SelfGraph(HydraDBStore(url, auth=("neo4j", token)), namespace=NAMESPACE) as graph:
        await graph.insert.facts(facts)
        found = (await graph.relations.list(from_entity="person:test")).items
        props = [r.properties for r in found]
        if props != [{"start": "1997-05", "end": "2009-06"}]:
            sys.exit(f"SelfGraph round trip returned unexpected relations: {props}")


def main() -> None:
    url, token = settings()
    print(f"HydraDB    {check_version(url, token)}")
    asyncio.run(check_round_trip(url, token))
    print(f"SelfGraph  {version('selfgraph')} (wrote and read a dated relation through HydraDB)")


if __name__ == "__main__":
    main()
