"""The online copy of the demo. A host like Vercel cannot keep a HydraDB node running, so it answers from
demo/hosted.json: the facts exactly as HydraDB returned them. The date check is the one `make demo` uses.
Standard library only."""

import json
from dataclasses import asdict
from pathlib import Path

from .dates import Fact, bound
from .verdict import YEAR, verdict

SAVED = Path(__file__).resolve().parents[2] / "demo" / "hosted.json"


def people() -> list[dict]:
    return json.loads(SAVED.read_text(encoding="utf-8"))


def check(person: str, date: str) -> dict:
    day = bound(date, upper=False)
    roles = next((p["roles"] for p in people() if p["id"] == person), None)
    if roles is None or not day or len(date) != 10:
        raise ValueError("give a listed person and a date as YYYY-MM-DD")
    # the same overlap that `make demo` asks HydraDB for
    near = [f for f in (Fact(**r) for r in roles) if f.low <= day and f.high >= day - YEAR]
    best, found = verdict(near, day)
    return {"verdict": best, "roles": [asdict(f) | {"status": s} for f, s in found], "ms": None}
