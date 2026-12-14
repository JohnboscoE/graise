"""Shared by the online copy's two functions."""

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


class Reply(BaseHTTPRequestHandler):
    def answer(self, call) -> None:
        asked = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        try:
            code, body = 200, call(asked)
        except ValueError as exc:
            code, body = 400, {"error": str(exc)}
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
