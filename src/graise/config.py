"""Paths and settings. Secrets come from the environment or the git-ignored .env file."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "timeqa"
RESULTS = ROOT / "results"
HOME = Path(os.environ.get("GRAISE_HOME") or Path.home() / ".graise")
CACHE = HOME / "cache"

# LLM_FRESH=<name> pays for every reply again: saved replies are ignored, and the new ones and their graph are kept
# apart under that name.
FRESH = os.environ.get("LLM_FRESH", "")
REPLIES = CACHE / (f"fresh-{FRESH}" if FRESH else "") / "replies.jsonl"

EMBED_MODEL = "BAAI/bge-small-en-v1.5"


def load_env(path: Path = ROOT / ".env") -> None:
    """Read KEY=value lines into the environment; variables already set win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.strip().partition("=")
        value = value.strip().strip("\"'")
        if sep and value and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value)
