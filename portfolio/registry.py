"""Typed registry of the GitHub projects under test, loaded from targets.yaml."""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

REGISTRY_FILE = Path(__file__).with_name("targets.yaml")
# Git-ignored, because this repository is public and must not name private ones.
PRIVATE_FILE = Path(__file__).with_name("targets.private.yaml")


class _Strict(BaseModel):
    # A misspelled key in targets.yaml must fail loudly rather than disable a check.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Container(_Strict):
    """A disposable Docker container that a service depends on, such as its database."""

    image: str
    port: int
    ready: list[str] = Field(min_length=1, description="Command that succeeds inside the container once it is usable")
    env: dict[str, str] = {}
    provides: dict[str, str] = Field(description="Service variables; {address} becomes the container's host:port")


class Project(_Strict):
    """What it takes to run code from a repository."""

    repo: str
    private: bool = Field(default=False, description="Set for entries of targets.private.yaml; clones over SSH")
    cwd: str = "backend"
    install: list[str] = Field(default=["-r", "backend/requirements.txt"], description="uv pip install arguments")
    python: str = "3.11"
    env: dict[str, str] = {}
    container: Container | None = None
    prepare: list[list[str]] = Field(default=[], description="Commands to run in cwd once the container is up")


class Service(Project):
    """A backend that is cloned, installed and booted from source."""

    app: str = "app.main:app"
    server: str = Field(default="uvicorn", pattern="^(uvicorn|gunicorn)$")
    command: list[str] | None = Field(default=None, description="Start command for other stacks; must listen on $PORT")
    health: str = "/health"
    endpoints: list[str] = Field(default=[], description="Paths to smoke test when the app publishes no OpenAPI spec")
    openapi: bool = True

    @model_validator(mode="after")
    def _needs_something_to_test(self) -> "Service":
        if not self.openapi and not self.endpoints:
            raise ValueError(f"{self.repo}: list endpoints when openapi is false")
        if not self.install and not self.command:
            raise ValueError(f"{self.repo}: a Python service needs something to install")
        return self


class Suite(Project):
    """The project's own tests: pytest, unless it has another command."""

    paths: list[str] = Field(default=[], description="Arguments for pytest; empty uses the project's own defaults")
    command: list[str] | None = Field(default=None, description="Test command for other stacks; must exit with 0")

    @model_validator(mode="after")
    def _needs_a_runner(self) -> "Suite":
        if not self.install and not self.command:
            raise ValueError(f"{self.repo}: a pytest suite needs something to install")
        return self


class Registry(_Strict):
    owner: str
    sites: list[str]
    services: list[Service]
    suites: list[Suite] = []
    excluded: dict[str, str] = Field(description="Repository name -> reason it is not tested")

    def site_url(self, repo: str) -> str:
        return f"https://{self.owner.lower()}.github.io/{repo}/"

    @property
    def known_repos(self) -> set[str]:
        """Public repositories that are accounted for."""
        private = {p.repo for p in [*self.services, *self.suites] if p.private}
        return {*self.sites, *self.projects, *self.excluded} - private

    @property
    def projects(self) -> list[str]:
        """Repositories whose code is run, as a service, a suite or both."""
        return sorted({p.repo for p in [*self.services, *self.suites]})

    @model_validator(mode="after")
    def _consistent(self) -> "Registry":
        services = [s.repo for s in self.services]
        suites = [s.repo for s in self.suites]
        for names in (self.sites, services, suites):
            if len(names) != len(set(names)):
                raise ValueError("duplicate repository in registry")
        if clash := set(self.excluded) & {*self.sites, *services, *suites}:
            raise ValueError(f"both tested and excluded: {sorted(clash)}")
        return self


@lru_cache
def load_registry(path: Path = REGISTRY_FILE, private_path: Path = PRIVATE_FILE) -> Registry:
    """Load the public registry, plus the private repositories when this machine has a file for them."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if private_path.exists():
        private = yaml.safe_load(private_path.read_text(encoding="utf-8")) or {}
        if unknown := set(private) - {"services", "suites"}:
            raise ValueError(f"{private_path.name}: unexpected keys {sorted(unknown)}")
        for group, entries in private.items():
            data[group] = [*data.get(group, []), *({**entry, "private": True} for entry in entries)]
    return Registry.model_validate(data)
