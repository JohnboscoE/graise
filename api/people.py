import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _reply import Reply  # noqa: E402
from graise import hosted  # noqa: E402


class handler(Reply):
    def do_GET(self) -> None:
        self.send(200, hosted.people())
