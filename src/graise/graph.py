"""The dated-fact graph: SelfGraph writes it, HydraDB holds it and checks the dates."""

import hashlib
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone

from selfgraph import HydraDBStore, SelfGraph
from selfgraph.ids import entity_id
from selfgraph.models import EntityInput, EvidenceInput, Extraction, RelationInput

# HydraDB finds a node by its integer id in constant time. Matching on SelfGraph's own
# id (`sid`) took 2.2 s on 3,200 relations, so we compute the integer the way the store does.
from selfgraph.stores.hydradb import _sk as internal_id

from .config import HOME, load_env
from .dates import interval
from .load import Page

# relation type -> (type of its object, what it covers)
RELATIONS = {
    "HELD_POSITION": ("Position", "office, post, title or rank the subject held, with its constituency or place"),
    "PLAYED_FOR": ("Team", "sports team the subject played for"),
    "COACHED": ("Team", "team the subject coached or managed"),
    "EMPLOYED_BY": ("Organization", "employer, university or company the subject worked for"),
    "EDUCATED_AT": ("Organization", "school, college or university the subject attended"),
    "SPOUSE_OF": ("Person", "husband, wife or partner"),
    "MEMBER_OF_PARTY": ("Party", "political party"),
    "MEMBER_OF": ("Organization", "group, band, society, committee or other body the subject belonged to"),
    "LED_BY": ("Person", "chair, head, mayor, director, head coach or chief executive of the subject"),
    "OWNED_BY": ("Organization", "owner or parent organization of the subject"),
    "OPERATED_BY": ("Organization", "operator, user or maintainer of the subject"),
    "LOCATED_IN": ("Place", "place where the subject lived, worked, was based or lay"),
    "NAMED": ("Name", "name the subject had"),
    "HAS_STATUS": ("Status", "status, class, league, award or designation of the subject"),
    "OTHER": ("Thing", "any other dated fact about the subject"),
}
PERSON_ONLY = {"HELD_POSITION", "PLAYED_FOR", "COACHED", "EMPLOYED_BY", "EDUCATED_AT", "SPOUSE_OF", "MEMBER_OF_PARTY"}
SUBJECT = "SUBJECT"  # what extraction calls the page's subject, whatever the passage calls it


@dataclass(frozen=True)
class Fact:
    id: str
    relation: str
    value: str  # the object as the source words it
    start: str
    end: str
    low: int
    high: int
    source: str  # the sentence it comes from
    page: str


def address() -> tuple[str, str]:
    """HydraDB's URL and token: from the settings, or the local node started by `make db-start`."""
    load_env()
    url, token = os.environ.get("HYDRADB_URL"), os.environ.get("HYDRADB_TOKEN")
    if url and not token:
        raise SystemExit("HYDRADB_URL is set, so HYDRADB_TOKEN is needed too. Leave both empty to use the local node.")
    return url or "bolt://127.0.0.1:7687", token or (HOME / "hydradb" / "auth-token").read_text().strip()


@asynccontextmanager
async def connect(ns: str) -> AsyncIterator[SelfGraph]:
    url, token = address()
    async with SelfGraph(
        HydraDBStore(url, auth=("neo4j", token)), namespace=ns, resolver="exact", contradiction="off"
    ) as graph:
        yield graph


def _letters(text: str) -> str:
    """Text without spacing and punctuation, which the model does not always copy exactly."""
    return re.sub(r"\W+", "", text).lower()


def source_sentence(text: str, value: str, start: str, end: str) -> str:
    """The sentence that supports a fact: it names the value and, if one does, also a year of the period."""
    sentences = re.split(r"(?<=[.!?]) +", text)
    named = [s for s in sentences if _letters(value) in _letters(s)]
    years = {d[:4] for d in (start, end) if d[:4].isdigit()}
    return max(named, key=lambda s: sum(y in s for y in years), default="").strip()


def plain_name(value: str) -> str:
    """Drop what is not part of a name: "North American Aviation ( NAA )", "29th mayor of San Diego"."""
    value = re.sub(r"^\d+(st|nd|rd|th) (?=[a-z])", "", value)
    return re.sub(r"\s*\(\s*[A-Z][\w-]{1,14}\s*\)$", "", value) or value


def is_subject(name: str | None, page: Page) -> bool:
    """Extraction is told to write SUBJECT but sometimes writes the name, or a part of it."""
    words = {w for w in re.findall(r"\w+", page.name.lower()) if len(w) > 2}
    return name == SUBJECT or bool(words & set(re.findall(r"\w+", (name or "").lower())))


def to_stints(extracted: Extraction, page: Page) -> tuple[Extraction, list[dict]]:
    """Give every period of an extracted relation its own relation.

    SelfGraph keeps one relation per (subject, type, object), so two spells in one role would
    overwrite each other. Extraction therefore records periods as properties, "start/end": wording,
    which do survive that merge, and here each becomes a relation with its own id and dates.
    Returns the facts to insert and, for each, the columns the date check needs.
    """
    names = {entity_id(e.type, e.name): e.name for e in extracted.entities}
    found = []
    for relation in extracted.relations:
        if not is_subject(names.get(relation.from_entity), page) or names.get(relation.to_entity) in (None, SUBJECT):
            continue
        kind = relation.type if relation.type in RELATIONS else "OTHER"
        for period, wording in relation.properties.items():
            start, sep, end = (part.strip() for part in period.partition("/"))
            dates = interval(start, end) if sep else None
            if dates and isinstance(wording, str) and wording.strip():
                value = plain_name(wording.strip())
                found.append((relation, kind, names[relation.to_entity], start, end, dates, value))

    person = any(kind in PERSON_ONLY for _, kind, *_ in found)
    subject = EntityInput(
        type="Person" if person else "Subject",
        name=page.name,
        aliases=[re.sub(r" \(.*\)$", "", page.name)],  # questions say "Ian Gibson", not "Ian Gibson (politician)"
        properties={"page": page.id},
    )
    subject_id = entity_id(subject.type, subject.name)
    entities, relations, columns = {subject_id: subject}, {}, []
    for relation, kind, name, start, end, (low, high), wording in found:
        target = EntityInput(type=RELATIONS[kind][0], name=name)
        target_id = entity_id(target.type, target.name)
        key = hashlib.sha256(f"{page.id}|{kind}|{target_id}|{low}|{high}".encode()).hexdigest()[:20]
        rid = f"relation:{key}"
        if rid in relations:
            continue
        entities.setdefault(target_id, target)
        source = source_sentence(page.text, wording, start, end)
        relations[rid] = RelationInput(
            id=rid,
            from_entity=subject_id,
            type=kind,
            to_entity=target_id,
            properties={"start": start, "end": end, "value": wording, "source_text": source},
            event_time=datetime(low // 10000, low // 100 % 100, low % 100, tzinfo=timezone.utc) if low else None,
            evidence=[EvidenceInput(source_id=page.id, quote=source or None)],
        )
        columns.append(
            {"subject": subject_id, "sid": rid, "low": low, "high": high, "start": start, "end": end}
            | {"value": wording, "source": source, "page": page.id}
        )
    return Extraction(entities=list(entities.values()), relations=list(relations.values())), columns


async def set_columns(graph: SelfGraph, ns: str, columns: list[dict]) -> None:
    """Copy dates onto the stored relations. SelfGraph keeps properties in one JSON string, which Cypher cannot filter."""
    rows = [{**c, "subject": internal_id(ns, c["subject"])} for c in columns]
    for lo in range(0, len(rows), 500):
        await graph.run_cypher(
            "UNWIND $rows AS row MATCH (a {id: row.subject})-[r:RELATES {sid: row.sid}]->() "
            "SET r.g_low = row.low, r.g_high = row.high, r.g_start = row.start, r.g_end = row.end, "
            "r.g_value = row.value, r.g_source = row.source, r.g_page = row.page",
            {"rows": rows[lo : lo + 500]},
        )


async def facts(
    graph: SelfGraph, ns: str, subject_id: str, relations: list[str], window: tuple[int, int] | None
) -> list[Fact]:
    """The subject's facts of the given types. With a window, HydraDB returns only those whose dates overlap it."""
    params: dict = {"subject": internal_id(ns, subject_id), "ns": ns}
    where = ["r.ns = $ns", "r.is_current = true"]
    if relations:
        where.append("(" + " OR ".join(f"r.etype = $t{i}" for i in range(len(relations))) + ")")
        params |= {f"t{i}": t for i, t in enumerate(relations)}
    if window:
        where.append("r.g_low <= $high AND r.g_high >= $low")
        params |= {"low": window[0], "high": window[1]}
    result = await graph.run_cypher(
        f"MATCH (a {{id: $subject}})-[r:RELATES]->(b) WHERE {' AND '.join(where)} "
        "RETURN r.sid AS id, r.etype AS relation, r.g_value AS value, r.g_start AS start, r.g_end AS end_, "
        "r.g_low AS low, r.g_high AS high, r.g_source AS source, r.g_page AS page",
        params,
    )
    rows = [Fact(**{("end" if k == "end_" else k): v for k, v in dict(row).items()}) for row in result.rows]
    return sorted(rows, key=lambda f: (f.low, f.high, f.value))
