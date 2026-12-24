"""Fixtures for offline unit tests."""

import pytest


@pytest.fixture(autouse=True)
def mock_external_api() -> None:
    """Replace the root fixture: the runner tests talk to a real local server, even in CI."""
