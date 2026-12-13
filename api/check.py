import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _reply import Reply  # noqa: E402
from graise import hosted  # noqa: E402


class handler(Reply):
    def do_GET(self) -> None:
        asked = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        try:
            self.send(200, hosted.check(asked.get("person", ""), asked.get("date", "")))
        except ValueError as exc:
            self.send(400, {"error": str(exc)})
