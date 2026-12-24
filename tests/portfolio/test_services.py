"""Contract checks for every backend, booted from its latest source."""

import allure
import pytest
import requests

from portfolio.contract import BODY_METHODS, Spec, operations, requires_body, schema_errors
from portfolio.registry import load_registry
from portfolio.runner import RunningService, ServiceError

pytestmark = [
    pytest.mark.portfolio,
    pytest.mark.external,
    pytest.mark.api,
    pytest.mark.slow,
    allure.feature("Portfolio services"),
    pytest.mark.parametrize(
        "boot_result",
        # The group keeps a service on one worker, so parallel runs boot it only once.
        [pytest.param(s, id=s.repo, marks=pytest.mark.xdist_group(s.repo)) for s in load_registry().services],
        indirect=True,
    ),
]

TIMEOUT = 15
FOREIGN_ORIGIN = "https://attacker.example"


@pytest.fixture
def spec(running: RunningService) -> Spec:
    if not running.service.openapi:
        pytest.skip("project does not publish an OpenAPI document")
    response = requests.get(f"{running.base_url}/openapi.json", timeout=TIMEOUT)
    assert response.status_code == 200, f"openapi.json returned {response.status_code}:\n{running.log_tail()}"
    document: Spec = response.json()
    return document


@pytest.mark.smoke
def test_boots(boot_result: RunningService | ServiceError) -> None:
    """A fresh clone installs and starts using only what the repository declares."""
    if isinstance(boot_result, ServiceError):
        pytest.fail(str(boot_result), pytrace=False)


@pytest.mark.smoke
def test_health(running: RunningService) -> None:
    response = requests.get(running.base_url + running.service.health, timeout=TIMEOUT)
    assert response.status_code == 200, running.log_tail()


def test_listed_endpoints_respond(running: RunningService) -> None:
    if not running.service.endpoints:
        pytest.skip("covered by the OpenAPI checks")
    statuses = {
        path: requests.get(running.base_url + path, timeout=TIMEOUT).status_code for path in running.service.endpoints
    }
    assert set(statuses.values()) == {200}, statuses


def test_get_operations_honour_contract(running: RunningService, spec: Spec) -> None:
    """No GET crashes, and every JSON response matches its documented schema."""
    problems = []
    for operation in operations(spec, "get"):
        try:
            # Streaming avoids hanging on server-sent events, whose bodies never end.
            with requests.get(
                running.base_url + operation.path, params=operation.params, timeout=TIMEOUT, stream=True
            ) as response:
                if response.status_code == 500:
                    problems.append(f"{operation.label}: crashed with 500")
                elif "text/event-stream" not in response.headers.get("Content-Type", ""):
                    problems += [f"{operation.label}: {e}" for e in schema_errors(operation, response, spec)]
        except requests.RequestException as exc:
            problems.append(f"{operation.label}: {type(exc).__name__}")
    assert not problems, "\n".join([*problems, "--- server log ---", running.log_tail()])


def test_malformed_json_is_rejected(running: RunningService, spec: Spec) -> None:
    """Invalid JSON gets a 4xx, never a crash or a success."""
    problems = []
    for operation in operations(spec, *BODY_METHODS):
        if not requires_body(operation, spec):
            continue
        response = requests.request(
            operation.method,
            running.base_url + operation.path,
            params=operation.params,
            data="{not json",
            headers={"Content-Type": "application/json"},
            timeout=TIMEOUT,
        )
        if not 400 <= response.status_code < 500:
            problems.append(f"{operation.label}: {response.status_code}")
    assert not problems, "\n".join([*problems, "--- server log ---", running.log_tail()])


@allure.story("Security")
def test_cors_does_not_trust_any_origin_with_credentials(running: RunningService) -> None:
    """Reflecting any origin with credentials lets other websites act as a signed-in user."""
    headers = requests.options(
        running.base_url + running.service.health,
        headers={"Origin": FOREIGN_ORIGIN, "Access-Control-Request-Method": "GET"},
        timeout=TIMEOUT,
    ).headers
    trusted = (
        headers.get("Access-Control-Allow-Origin") == FOREIGN_ORIGIN
        and headers.get("Access-Control-Allow-Credentials") == "true"
    )
    assert not trusted, "allow_origins=['*'] is combined with allow_credentials=True"
