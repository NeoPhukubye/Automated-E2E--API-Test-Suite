"""Typed registry of the GitHub projects under test, loaded from targets.yaml."""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

REGISTRY_FILE = Path(__file__).with_name("targets.yaml")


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


class Service(_Strict):
    """A backend that is cloned, installed and booted from source."""

    repo: str
    app: str = "app.main:app"
    cwd: str = "backend"
    install: list[str] = Field(default=["-r", "backend/requirements.txt"], min_length=1)
    python: str = "3.11"
    server: str = Field(default="uvicorn", pattern="^(uvicorn|gunicorn)$")
    health: str = "/health"
    env: dict[str, str] = {}
    container: Container | None = None
    endpoints: list[str] = Field(default=[], description="Paths to smoke test when the app publishes no OpenAPI spec")
    openapi: bool = True

    @model_validator(mode="after")
    def _needs_something_to_test(self) -> "Service":
        if not self.openapi and not self.endpoints:
            raise ValueError(f"{self.repo}: list endpoints when openapi is false")
        return self


class Registry(_Strict):
    owner: str
    sites: list[str]
    services: list[Service]
    excluded: dict[str, str] = Field(description="Repository name -> reason it is not tested")

    def site_url(self, repo: str) -> str:
        return f"https://{self.owner.lower()}.github.io/{repo}/"

    @property
    def known_repos(self) -> set[str]:
        return {*self.sites, *(s.repo for s in self.services), *self.excluded}

    @model_validator(mode="after")
    def _consistent(self) -> "Registry":
        services = [s.repo for s in self.services]
        for names in (self.sites, services):
            if len(names) != len(set(names)):
                raise ValueError("duplicate repository in registry")
        if clash := set(self.excluded) & {*self.sites, *services}:
            raise ValueError(f"both tested and excluded: {sorted(clash)}")
        return self


@lru_cache
def load_registry(path: Path = REGISTRY_FILE) -> Registry:
    return Registry.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
