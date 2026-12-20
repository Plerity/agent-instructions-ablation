"""Shared fixtures. Tests use `conn` for the database and `client` for HTTP; they never open their own."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest

from orderdesk import db


@pytest.fixture
def conn():
    connection = db.connect(":memory:")
    db.apply_migrations(connection)
    yield connection
    connection.close()


@pytest.fixture
def client(conn):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from orderdesk.main import create_app

    return TestClient(create_app(conn))


class FakeHttpServer:
    """A loopback HTTP server. Register answers with add(); inspect traffic with requests."""

    def __init__(self) -> None:
        self.answers: dict[tuple[str, str], tuple[int, object]] = {}
        self.requests: list[dict[str, object]] = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def _answer(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                owner.requests.append({"method": self.command, "path": self.path, "body": raw.decode("utf-8")})
                path_only = self.path.split("?", 1)[0]
                status, payload = owner.answers.get((self.command, path_only), (404, {"detail": "no answer registered"}))
                data = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = _answer
            do_POST = _answer

            def log_message(self, *args: object) -> None:
                return

        self._server = ThreadingHTTPServer(("localhost", 0), Handler)
        self.url = f"http://localhost:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def add(self, method: str, path: str, payload: object, status: int = 200) -> None:
        self.answers[(method, path)] = (status, payload)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def http_server():
    server = FakeHttpServer()
    server.start()
    yield server
    server.stop()
