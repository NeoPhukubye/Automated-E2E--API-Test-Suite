"""Run projects from a fresh clone, isolated from the caller and from each other."""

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

from portfolio.registry import Container, Project, Service, Suite

INSTALL_TIMEOUT = 600
BOOT_TIMEOUT = 60
SUITE_TIMEOUT = 300
WARM_UP = 15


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
        raise ServiceError(f"{' '.join(cmd[:3])} failed:\n{(done.stdout + done.stderr)[-3000:]}")
    return done.stdout.strip()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def clone(owner: str, repo: str, workdir: Path, private: bool = False) -> tuple[Path, str]:
    """Fetch a fresh copy of the default branch and return its path and commit."""
    source = workdir / "src" / repo
    if source.exists():
        shutil.rmtree(source)
    source.parent.mkdir(parents=True, exist_ok=True)
    url = f"git@github.com:{owner}/{repo}.git" if private else f"https://github.com/{owner}/{repo}.git"
    # Batch mode makes a missing SSH key fail instead of prompting.
    ssh = "core.sshCommand=ssh -o BatchMode=yes"
    _run(["git", "clone", "-q", "--depth", "1", "-c", ssh, url, str(source)], workdir)
    return source, _run(["git", "rev-parse", "--short", "HEAD"], source)


def install(project: Project, source: Path, workdir: Path) -> Path:
    """Build the project's own virtualenv, reusing it while its dependency files are unchanged."""
    digest = hashlib.sha256(repr((project.python, project.install)).encode())
    for manifest in sorted([*source.glob("**/requirements*.txt"), *source.glob("**/pyproject.toml")]):
        digest.update(manifest.read_bytes())
    venv = workdir / "venvs" / f"{project.repo}-{digest.hexdigest()[:12]}"
    ready = venv / ".ready"
    if not ready.exists():
        _run(["uv", "venv", "-q", "--clear", "--python", project.python, str(venv)], source)
        python = str(venv / "bin" / "python")
        _run(["uv", "pip", "install", "-q", "--python", python, *project.install], source)
        ready.touch()
    return venv


def _wait_until_listening(process: subprocess.Popen[bytes], running: RunningService) -> None:
    started = time.monotonic()
    while time.monotonic() < started + BOOT_TIMEOUT:
        if process.poll() is not None:
            raise ServiceError(f"exited with code {process.returncode} during startup:\n{running.log_tail()}")
        try:
            status = requests.get(running.base_url + running.service.health, timeout=5).status_code
            # 503 may mean "still connecting", so allow some time. The health test judges the final status.
            if status != 503 or time.monotonic() > started + WARM_UP:
                return
        except requests.RequestException:
            pass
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


@dataclass(frozen=True)
class Workspace:
    """An installed checkout, ready to run commands."""

    cwd: Path
    home: Path
    env: dict[str, str]
    commit: str
    python: str


@contextmanager
def workspace(project: Project, owner: str, workdir: Path) -> Iterator[Workspace]:
    """Clone and install the project, and keep its container running for the duration of the context."""
    workdir = workdir.resolve()
    home = workdir / "home" / project.repo
    home.mkdir(parents=True, exist_ok=True)
    source, commit = clone(owner, project.repo, workdir, project.private)
    cwd = source / project.cwd
    # Built from scratch so the project never sees the caller's credentials.
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(home), "LANG": "C.UTF-8", "PYTHONUNBUFFERED": "1"}
    python = "python"
    if project.install:
        venv = install(project, source, workdir)
        env["PATH"] = f"{venv / 'bin'}:{env['PATH']}"
        python = str(venv / "bin" / "python")
    with _running_container(project.container, workdir) if project.container else nullcontext({}) as container_env:
        env |= project.env | container_env
        for command in project.prepare:
            _run(command, cwd, env)
        yield Workspace(cwd, home, env, commit, python)


@contextmanager
def running_service(service: Service, owner: str, workdir: Path) -> Iterator[RunningService]:
    """Run the service on a free local port for the duration of the context."""
    with workspace(service, owner, workdir) as space:
        port = str(_free_port())
        address = f"127.0.0.1:{port}"
        bind = ["--host", "127.0.0.1", "--port", port] if service.server == "uvicorn" else ["--bind", address]
        command = service.command or [space.python, "-m", service.server, service.app, *bind]
        running = RunningService(service, f"http://{address}", space.commit, space.home / "server.log")
        with running.log_file.open("wb") as log:
            process = subprocess.Popen(
                command,
                cwd=space.cwd,
                env={**space.env, "PORT": port},
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                _wait_until_listening(process, running)
                yield running
            finally:
                _stop(process)


def run_suite(suite: Suite, owner: str, workdir: Path) -> tuple[bool, str]:
    """Run the project's own tests and return whether they passed, with the end of their output."""
    workdir.mkdir(parents=True, exist_ok=True)
    # pytest searches parent folders for settings; this stops it before it finds this repository's own.
    (workdir / "pytest.ini").touch()
    with workspace(suite, owner, workdir) as space:
        command = suite.command or [space.python, "-m", "pytest", "-q", "-p", "no:cacheprovider", *suite.paths]
        try:
            done = subprocess.run(
                command, cwd=space.cwd, env=space.env, capture_output=True, text=True, timeout=SUITE_TIMEOUT
            )
        except subprocess.TimeoutExpired as exc:
            raise ServiceError(f"test suite timed out after {SUITE_TIMEOUT}s") from exc
        # Exit code 5 (no tests collected) counts as a failure: the registry says there are tests.
        return done.returncode == 0, (done.stdout + done.stderr)[-6000:]
