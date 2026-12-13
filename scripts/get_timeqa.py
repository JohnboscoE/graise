"""Download the TimeQA files Graise uses, pinned to one commit and checked by sha256."""

import hashlib
import sys
import urllib.request
from pathlib import Path

COMMIT = "38b05989070c1168b2bef3d5a2656afeeba763dc"
BASE = f"https://raw.githubusercontent.com/wenhuchen/Time-Sensitive-QA/{COMMIT}/"
FILES = {
    "utils.py": "e7baa25dc927032a9ee08bf720304e9b47bb3c49c89d0a006e6691b064060e07",
    "relations.json": "37471b7ef67e7606b4867a0c89f0f1e12acd29e9d5c6984008b76e2e6ee5bd17",
    "Process.ipynb": "8cf76f9f08cd675e9ce1072a57335abaf1da47cd3ca2010eb9ae8fa22ec21c3d",
    "LICENSE": "ba5d7b48847d18655a1a552dc6ec6b44bd7f5782b1a775e293f65250f3dd7440",
    "dataset/dev.hard.json": "de3d9f714ed4656f967847470e07180cb08b9339bc4ac365f8a7f9b621b789f0",
    "dataset/test.hard.json": "e4df93f2c988ede5e3c24fd509653212d196f4d2d439139581ec2e2eebd0107f",
    "dataset/annotated_dev.json": "7d851056974c2af85abc2167a4416a8b376a3f4e84541af488b6197edd76a4f7",
    "dataset/annotated_test.json": "848226a51b31ca71f888e48ee799f48e7490161fad551822285257bb8cc884dc",
}


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main() -> None:
    root = Path(__file__).resolve().parent.parent / "data" / "timeqa"
    for name, want in FILES.items():
        dest = root / name
        if dest.exists() and sha256(dest) == want:
            print(f"ok        {name}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        partial = dest.with_name(dest.name + ".partial")
        urllib.request.urlretrieve(BASE + name, partial)
        got = sha256(partial)
        if got != want:
            partial.unlink()
            sys.exit(f"hash mismatch for {name}: expected {want}, got {got}")
        partial.replace(dest)
        print(f"fetched   {name}")


if __name__ == "__main__":
    main()
