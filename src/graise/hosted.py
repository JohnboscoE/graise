"""The online copy of the desk. A host like Vercel cannot keep a HydraDB node running, so it answers from
demo/hosted.json: the sample customers' posts exactly as HydraDB returned them. The rules are the ones `make demo` uses.
It stores nothing: the visitor's marks come with each request and stay in their browser. Standard library only."""

import json
from pathlib import Path

from .casework import customer_list, customer_page

SAVED = Path(__file__).resolve().parents[2] / "demo" / "hosted.json"


def _page(customer: dict, asked: dict[str, str]) -> dict:
    marks = {post: side == "yes" for side in ("yes", "no") for post in asked.get(side, "").split(",")}
    own = {p["id"]: marks[p["id"]] for p in customer["posts"] if p["id"] in marks}
    return customer_page(customer, own, asked.get("date", ""))


def _customers() -> list[dict]:
    return json.loads(SAVED.read_text(encoding="utf-8"))


def desk(asked: dict[str, str]) -> dict:
    rows = customer_list([_page(c, asked) for c in _customers()])
    return {"customers": [r | {"decision": None} for r in rows], "ms": None, "saved": True, "date": asked.get("date", "")}


def customer(asked: dict[str, str]) -> dict:
    found = next((c for c in _customers() if c["id"] == asked.get("id")), None)
    if not found:
        raise ValueError("This customer is not on the list.")
    return _page(found, asked) | {"decisions": [], "ms": None, "saved": True}
