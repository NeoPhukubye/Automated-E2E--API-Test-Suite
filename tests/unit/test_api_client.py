"""Offline tests of the API client against a local server."""

import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from utils.api_client import APIClient, APIClientAuthError, APIClientRateLimitError, APIClientRequestError


@dataclass
class Server:
    url: str = ""
    statuses: list[int] = field(default_factory=list)
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0
    methods: list[str] = field(default_factory=list)


@pytest.fixture
def server() -> Iterator[Server]:
    """Answer with the scripted statuses in order, repeating the last one, and record each request."""
    state = Server()

    class Handler(BaseHTTPRequestHandler):
        def respond(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            state.methods.append(self.command)
            time.sleep(state.delay)
            self.send_response(state.statuses.pop(0) if len(state.statuses) > 1 else state.statuses[0])
            for name, value in state.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = respond

        def log_message(self, *args: object) -> None:
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{httpd.server_port}"
    yield state
    httpd.shutdown()
    httpd.server_close()


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_retries_idempotent_requests_after_a_server_error(server: Server, method: str) -> None:
    server.statuses = [503, 200]
    with APIClient(server.url, retries=1) as client:
        assert client.request(method, "/x").status_code == 200
    assert server.methods == [method, method]


@pytest.mark.parametrize("method", ["POST", "PATCH"])
def test_never_repeats_a_write_that_may_have_succeeded(server: Server, method: str) -> None:
    server.statuses = [503, 200]
    with APIClient(server.url, retries=1) as client:
        assert client.request(method, "/x", json={}).status_code == 503
    assert server.methods == [method]


@pytest.mark.parametrize("status", [403, 429])
def test_retries_a_write_that_was_turned_away(server: Server, status: int) -> None:
    server.statuses = [status, 201]
    with APIClient(server.url, retries=1) as client:
        assert client.post("/x", json={}).status_code == 201
    assert server.methods == ["POST", "POST"]


def test_returns_the_last_response_when_retries_run_out(server: Server) -> None:
    server.statuses = [503]
    with APIClient(server.url, retries=1) as client:
        assert client.get("/x").status_code == 503
    assert len(server.methods) == 2


def test_timeout_raises_with_the_request_log(server: Server) -> None:
    server.statuses, server.delay = [200], 0.5
    with APIClient(server.url, retries=0) as client, pytest.raises(APIClientRequestError) as error:
        client.get("/slow", timeout=0.05)
    assert error.value.request_log is not None
    assert error.value.request_log.url == f"{server.url}/slow"


def test_refused_connection_raises() -> None:
    with APIClient("http://127.0.0.1:1", retries=0) as client, pytest.raises(APIClientRequestError):
        client.get("/x")


def test_raise_on_error_reports_auth_failures(server: Server) -> None:
    server.statuses = [401]
    with APIClient(server.url, retries=0, raise_on_error=True) as client, pytest.raises(APIClientAuthError):
        client.get("/x")


def test_raise_on_error_exposes_retry_after(server: Server) -> None:
    server.statuses, server.headers = [429], {"Retry-After": "7"}
    with (
        APIClient(server.url, retries=0, raise_on_error=True) as client,
        pytest.raises(APIClientRateLimitError) as error,
    ):
        client.get("/x")
    assert error.value.retry_after == 7
