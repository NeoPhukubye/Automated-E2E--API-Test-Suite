"""Fixtures for tests that run against the owner's real projects."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from portfolio.registry import Registry, Service, load_registry
from portfolio.runner import RunningService, ServiceError, running_service

WORKDIR = Path(os.getenv("PORTFOLIO_WORKDIR", ".portfolio"))


@pytest.fixture(autouse=True)
def mock_external_api() -> None:
    """Replace the root fixture: these tests must reach the real targets, even in CI."""


@pytest.fixture(scope="session")
def registry() -> Registry:
    return load_registry()


@pytest.fixture(scope="module")
def boot_result(request: pytest.FixtureRequest, registry: Registry) -> Iterator[RunningService | ServiceError]:
    """Boot the parametrized service once for all of its tests."""
    service: Service = request.param
    try:
        with running_service(service, registry.owner, WORKDIR) as running:
            yield running
    except ServiceError as exc:
        yield exc


@pytest.fixture
def running(boot_result: RunningService | ServiceError) -> RunningService:
    """Provide the running service; test_boots reports the reason when there is none."""
    if isinstance(boot_result, ServiceError):
        pytest.skip("service did not boot")
    return boot_result
