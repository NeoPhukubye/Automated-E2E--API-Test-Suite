"""Offline tests for the service runner, using a throwaway WSGI app instead of a clone."""

import sys
from pathlib import Path

import pytest
import requests

from portfolio import runner
from portfolio.registry import Service, Suite
from portfolio.runner import ServiceError, run_suite, running_service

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
    python = venv / "bin" / "python"
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    python.chmod(0o755)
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


def test_start_command_receives_a_port(tmp_path: Path) -> None:
    command = ["sh", "-c", f'exec "{sys.executable}" gunicorn.py ok --bind "127.0.0.1:$PORT"']
    custom = Service(repo="demo", cwd=".", install=[], command=command)
    with running_service(custom, "owner", tmp_path) as running:
        assert requests.get(running.base_url, timeout=5).ok


@pytest.mark.parametrize(
    ("body", "expected"), [("assert True", True), ("assert False", False), (None, False)], ids=["pass", "fail", "empty"]
)
def test_run_suite_reports_the_outcome(tmp_path: Path, body: str | None, expected: bool) -> None:
    if body:
        (tmp_path / "source" / "test_demo.py").write_text(f"def test_demo():\n    {body}\n")
    passed, output = run_suite(Suite(repo="demo", cwd="."), "owner", tmp_path)
    assert passed is expected, output


@pytest.mark.parametrize(("code", "expected"), [(0, True), (3, False)])
def test_run_suite_uses_a_custom_command(tmp_path: Path, code: int, expected: bool) -> None:
    suite = Suite(repo="demo", cwd=".", install=[], command=["sh", "-c", f"echo custom; exit {code}"])
    passed, output = run_suite(suite, "owner", tmp_path)
    assert passed is expected
    assert "custom" in output


def test_run_suite_ignores_settings_from_outside_the_workdir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "pytest.ini").write_text("[pytest]\naddopts = --no-such-option\n")
    source = tmp_path / "work" / "src" / "demo"
    source.mkdir(parents=True)
    (source / "test_demo.py").write_text("def test_demo():\n    pass\n")
    monkeypatch.setattr(runner, "clone", lambda *_: (source, "abc1234"))

    passed, output = run_suite(Suite(repo="demo", cwd="."), "owner", tmp_path / "work")

    assert passed, output
