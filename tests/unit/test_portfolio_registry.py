"""Offline tests for registry validation."""

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from portfolio.registry import Registry, load_registry

BASE: dict[str, Any] = {"owner": "Someone", "sites": ["a"], "services": [{"repo": "a"}], "excluded": {}}


def test_shipped_registry_is_valid() -> None:
    assert load_registry().services


def test_site_url_lowercases_only_the_owner() -> None:
    assert Registry(**{**BASE, "sites": ["My-App"]}).site_url("My-App") == "https://someone.github.io/My-App/"


@pytest.mark.parametrize(
    "change",
    [
        {"sites": ["a", "a"]},
        {"excluded": {"a": "also tested"}},
        {"services": [{"repo": "a", "helth": "/health"}]},
        {"services": [{"repo": "a", "openapi": False}]},
        {"services": [{"repo": "a", "server": "bash"}]},
        {"services": [{"repo": "a", "install": []}]},
        {"suites": [{"repo": "a"}, {"repo": "a"}]},
        {"suites": [{"repo": "a", "install": []}]},
    ],
    ids=[
        "duplicate",
        "tested-and-excluded",
        "misspelled-key",
        "nothing-to-test",
        "unknown-server",
        "nothing-to-run",
        "duplicate-suite",
        "suite-without-runner",
    ],
)
def test_rejects_invalid_registry(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Registry(**{**BASE, **change})


def test_private_repositories_are_tested_but_not_expected_to_be_public(tmp_path: Path) -> None:
    public, private = tmp_path / "public.yaml", tmp_path / "private.yaml"
    public.write_text("{owner: Someone, sites: [], services: [{repo: a}], excluded: {}}")
    private.write_text("suites: [{repo: secret}]")

    registry = load_registry(public, private)

    assert registry.projects == ["a", "secret"]
    assert registry.known_repos == {"a"}
    assert [s.private for s in registry.suites] == [True]


def test_private_file_accepts_only_code_groups(tmp_path: Path) -> None:
    public, private = tmp_path / "public.yaml", tmp_path / "private.yaml"
    public.write_text("{owner: Someone, sites: [], services: [{repo: a}], excluded: {}}")
    private.write_text("suite: [{repo: secret}]")

    with pytest.raises(ValueError, match="unexpected keys"):
        load_registry(public, private)
