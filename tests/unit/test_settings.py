"""Offline tests for settings."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from config.settings import Settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Hide the caller's variables and .env file."""
    monkeypatch.chdir(tmp_path)
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(
    ("mock_api", "ci", "expected"),
    [(None, None, False), (None, "true", True), ("false", "true", False), ("true", None, True), ("", "true", True)],
    ids=["local", "ci", "ci-forced-live", "local-mocked", "empty-means-unset"],
)
def test_when_the_mock_is_used(
    monkeypatch: pytest.MonkeyPatch, mock_api: str | None, ci: str | None, expected: bool
) -> None:
    for name, value in (("MOCK_API", mock_api), ("CI", ci)):
        if value is not None:
            monkeypatch.setenv(name, value)
    assert Settings().use_mock_api is expected


def test_trailing_slash_is_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BASE_URL", "https://example.com/")
    assert Settings().BASE_URL == "https://example.com"


@pytest.mark.parametrize(("name", "value"), [("BASE_URL", "example.com"), ("TIMEOUT", "0"), ("BROWSER", "netscape")])
def test_rejects_bad_values(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError, match=name):
        Settings()
