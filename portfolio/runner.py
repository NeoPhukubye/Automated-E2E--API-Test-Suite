"""Clone, install and boot a service in isolation, then tear it down."""

import hashlib
import os
import shutil
import signal
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path

import requests

from portfolio.registry import Container, Service

INSTALL_TIMEOUT = 600
BOOT_TIMEOUT = 60


class ServiceError(RuntimeError):
    """The project could not be cloned, installed or booted."""


@dataclass(frozen=True)
class RunningService:
    service: Service
    base_url: str
    commit: str
    log_file: Path

    def log_tail(self, lines: int = 40) -> str:
        return "\n".join(self.log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])


def _run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> str:
    try:
        done = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=INSTALL_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise ServiceError(f"{cmd[0]} {cmd[1]} timed out after {INSTALL_TIMEOUT}s") from exc
    if done.returncode:
        raise ServiceError(f"{' '.join(cmd[:3])} failed:\n{done.stderr[-3000:]}")
    return done.stdout.strip()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def clone(owner: str, repo: str, workdir: Path) -> tuple[Path, str]:
    """Fetch a fresh copy of the default branch and return its path and commit."""
    source = workdir / "src" / repo
    if source.exists():
        shutil.rmtree(source)
    source.parent.mkdir(parents=True, exist_ok=True)
    _run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{owner}/{repo}.git", str(source)], workdir)
    return source, _run(["git", "rev-parse", "--short", "HEAD"], source)


def install(service: Service, source: Path, workdir: Path) -> Path:
    """Build the service's own virtualenv, reusing it while its dependency files are unchanged."""
    digest = hashlib.sha256(repr((service.python, service.install)).encode())
    for manifest in sorted([*source.glob("**/requirements*.txt"), *source.glob("**/pyproject.toml")]):
        digest.update(manifest.read_bytes())
    venv = workdir / "venvs" / f"{service.repo}-{digest.hexdigest()[:12]}"
    ready = venv / ".ready"
    if not ready.exists():
        _run(["uv", "venv", "-q", "--clear", "--python", service.python, str(venv)], source)
        python = str(venv / "bin" / "python")
        _run(["uv", "pip", "install", "-q", "--python", python, *service.install], source)
        ready.touch()
    return venv


def _isolated_env(service: Service, venv: Path, home: Path) -> dict[str, str]:
    """Build a clean environment so the service never sees the caller's credentials."""
    return {
        "PATH": f"{venv / 'bin'}:/usr/local/bin:/usr/bin:/bin",
        "HOME": str(home),
        "LANG": "C.UTF-8",
        "PYTHONUNBUFFERED": "1",
        **service.env,
    }


def _wait_until_listening(process: subprocess.Popen[bytes], running: RunningService) -> None:
    deadline = time.monotonic() + BOOT_TIMEOUT
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ServiceError(f"exited with code {process.returncode} during startup:\n{running.log_tail()}")
        try:
            # Any HTTP answer means the app is up; the health test judges the status.
            requests.get(running.base_url + running.service.health, timeout=5)
            return
        except requests.RequestException:
            time.sleep(0.25)
    raise ServiceError(f"not reachable after {BOOT_TIMEOUT}s:\n{running.log_tail()}")


def _stop(process: subprocess.Popen[bytes]) -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
            process.wait(timeout=10)
            return
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            continue


@contextmanager
def _running_container(spec: Container, workdir: Path) -> Iterator[dict[str, str]]:
    """Run the container and yield the variables that point the service to it."""
    env = [arg for name, value in spec.env.items() for arg in ("-e", f"{name}={value}")]
    container = _run(["docker", "run", "--rm", "-d", "-p", f"127.0.0.1::{spec.port}", *env, spec.image], workdir)
    try:
        deadline = time.monotonic() + BOOT_TIMEOUT
        while subprocess.run(["docker", "exec", container, *spec.ready], capture_output=True).returncode:
            if time.monotonic() > deadline:
                raise ServiceError(f"container {spec.image} did not become ready")
            time.sleep(0.25)
        address = _run(["docker", "port", container, f"{spec.port}/tcp"], workdir).splitlines()[0]
        yield {name: value.format(address=address) for name, value in spec.provides.items()}
    finally:
        subprocess.run(["docker", "stop", "-t", "2", container], capture_output=True)


@contextmanager
def running_service(service: Service, owner: str, workdir: Path) -> Iterator[RunningService]:
    """Run the service on a free local port for the duration of the context."""
    workdir = workdir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    source, commit = clone(owner, service.repo, workdir)
    venv = install(service, source, workdir)
    home = workdir / "home" / service.repo
    home.mkdir(parents=True, exist_ok=True)

    address = f"127.0.0.1:{_free_port()}"
    host, port = address.split(":")
    bind = ["--host", host, "--port", port] if service.server == "uvicorn" else ["--bind", address]
    running = RunningService(service, f"http://{address}", commit, home / "server.log")
    container = _running_container(service.container, workdir) if service.container else nullcontext({})
    with container as container_env, running.log_file.open("wb") as log:
        process = subprocess.Popen(
            [str(venv / "bin" / "python"), "-m", service.server, service.app, *bind],
            cwd=source / service.cwd,
            env=_isolated_env(service, venv, home) | container_env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            _wait_until_listening(process, running)
            yield running
        finally:
            _stop(process)
