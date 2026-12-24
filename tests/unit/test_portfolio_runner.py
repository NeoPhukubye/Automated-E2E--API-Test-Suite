"""Offline tests for the service runner, using a throwaway WSGI app instead of a clone."""

import sys
from pathlib import Path

import pytest
import requests

from portfolio import runner
from portfolio.registry import Service
from portfolio.runner import ServiceError, running_service

# Stands in for `python -m gunicorn APP --bind HOST:PORT`.
FAKE_SERVER = """
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
if sys.argv[1] == "crash":
    sys.exit("missing setting")
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(dict(os.environ)).encode())
host, port = sys.argv[3].split(":")
HTTPServer((host, int(port)), Handler).serve_forever()
"""


@pytest.fixture(autouse=True)
def fake_checkout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    source, venv = tmp_path / "source", tmp_path / "venv"
    source.mkdir()
    (source / "gunicorn.py").write_text(FAKE_SERVER)
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").symlink_to(sys.executable)
    monkeypatch.setattr(runner, "clone", lambda *_: (source, "abc1234"))
    monkeypatch.setattr(runner, "install", lambda *_: venv)


def service(app: str) -> Service:
    return Service(repo="demo", app=app, cwd=".", server="gunicorn", env={"MODE": "test"})


def test_runs_without_the_callers_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "do-not-leak")
    with running_service(service("ok"), "owner", tmp_path) as running:
        env = requests.get(running.base_url, timeout=5).json()
    assert env["MODE"] == "test"
    assert "GITHUB_TOKEN" not in env


def test_stops_the_server_on_exit(tmp_path: Path) -> None:
    with running_service(service("ok"), "owner", tmp_path) as running:
        pass
    with pytest.raises(requests.ConnectionError):
        requests.get(running.base_url, timeout=5)


def test_startup_crash_includes_the_log(tmp_path: Path) -> None:
    with pytest.raises(ServiceError, match="missing setting"), running_service(service("crash"), "owner", tmp_path):
        pass
