"""Offline tests for registry validation."""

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
    ],
    ids=[
        "duplicate",
        "tested-and-excluded",
        "misspelled-key",
        "nothing-to-test",
        "unknown-server",
        "nothing-to-run",
        "duplicate-suite",
    ],
)
def test_rejects_invalid_registry(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Registry(**{**BASE, **change})
