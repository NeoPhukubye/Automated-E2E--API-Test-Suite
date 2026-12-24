"""Run each project's own unit tests from a fresh clone."""

import allure
import pytest

from portfolio.registry import Registry, Suite, load_registry
from portfolio.runner import ServiceError, run_suite
from tests.portfolio.conftest import WORKDIR

pytestmark = [pytest.mark.portfolio, pytest.mark.external, pytest.mark.slow, allure.feature("Portfolio suites")]


@pytest.mark.parametrize(
    "suite", [pytest.param(s, id=s.repo, marks=pytest.mark.xdist_group(s.repo)) for s in load_registry().suites]
)
def test_own_tests_pass(suite: Suite, registry: Registry) -> None:
    try:
        passed, output = run_suite(suite, registry.owner, WORKDIR)
    except ServiceError as exc:
        pytest.fail(str(exc), pytrace=False)
    if not passed:
        pytest.fail(output, pytrace=False)
