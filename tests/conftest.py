"""Root pytest fixtures shared across API and E2E tests."""

import logging
from collections.abc import Iterator

import allure
import pytest

from config.settings import (
    BASE_URL,
    BROWSER,
    HEADLESS,
    SLOW_MO,
    UI_BASE_URL,
    VIEWPORT_HEIGHT,
    VIEWPORT_WIDTH,
    settings,
)
from tests.mock_api import FakeStoreMock
from utils.api_client import APIClient, RequestLog
from utils.test_data import DataGenerator

# Configure logging for test debugging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ResponseStoringAPIClient:
    """Wrapper around APIClient that stores the last response on the test node.

    Enables Allure reporting to attach response details (status code, body)
    when API tests fail, which is essential for debugging 403 errors and
    JSON parsing failures in CI environments.
    """

    def __init__(self, client: APIClient, request):
        self._client = client
        self._request = request

    def _store(self, response):
        self._request.node.last_response = response
        return response

    def get(self, endpoint: str, **kwargs):
        return self._store(self._client.get(endpoint, **kwargs))

    def post(self, endpoint: str, json=None, **kwargs):
        return self._store(self._client.post(endpoint, json=json, **kwargs))

    def put(self, endpoint: str, json=None, **kwargs):
        return self._store(self._client.put(endpoint, json=json, **kwargs))

    def patch(self, endpoint: str, json=None, **kwargs):
        return self._store(self._client.patch(endpoint, json=json, **kwargs))

    def delete(self, endpoint: str, **kwargs):
        return self._store(self._client.delete(endpoint, **kwargs))

    def head(self, endpoint: str, **kwargs):
        return self._store(self._client.head(endpoint, **kwargs))

    def options(self, endpoint: str, **kwargs):
        return self._store(self._client.options(endpoint, **kwargs))

    def close(self) -> None:
        self._client.close()

    @property
    def base_url(self):
        return self._client.base_url

    @property
    def session(self):
        return self._client.session

    def get_last_request_log(self) -> RequestLog | None:
        """Get the last request log for debugging."""
        return self._client.get_last_request_log()


@pytest.fixture
def api(request):
    """Provide an API client that stores responses for Allure reporting."""
    client = APIClient(log_requests=True)
    request.node._api_client = client
    yield ResponseStoringAPIClient(client, request)
    client.close()


@pytest.fixture(scope="session")
def fake() -> DataGenerator:
    """Provide a shared DataGenerator instance for the test session."""
    return DataGenerator()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """Configure Playwright browser launch options from settings."""
    return {**browser_type_launch_args, "headless": HEADLESS, "slow_mo": SLOW_MO}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    """Configure Playwright browser context with base URL and viewport."""
    return {
        **browser_context_args,
        "base_url": UI_BASE_URL,
        "viewport": {"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
    }


@pytest.fixture(autouse=True)
def attach_api_response(request):
    """Attach API response details to Allure report on failure."""
    yield
    if hasattr(request.node, "rep_call") and request.node.rep_call.failed:
        if hasattr(request.node, "last_response"):
            response = request.node.last_response
            allure.attach(
                str(response.status_code),
                name="Status Code",
                attachment_type=allure.attachment_type.TEXT,
            )
            allure.attach(
                response.text[:2000],
                name="Response Body",
                attachment_type=allure.attachment_type.JSON,
            )
        # Also attach request log if available
        if hasattr(request.node, "_api_client"):
            log = request.node._api_client.get_last_request_log()
            if log:
                allure.attach(
                    f"{log.method} {log.url}",
                    name="Request",
                    attachment_type=allure.attachment_type.TEXT,
                )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Store test report on the item for fixture access."""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


def pytest_configure(config: pytest.Config) -> None:
    """Use the BROWSER setting unless --browser is given."""
    if not config.option.browser:
        config.option.browser = [BROWSER]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip timing tests under the mock: they would only measure the mock."""
    if settings.use_mock_api:
        for item in items:
            if item.get_closest_marker("performance"):
                item.add_marker(pytest.mark.skip(reason="response times are only meaningful against the live API"))


@pytest.fixture(autouse=True)
def mock_external_api(request: pytest.FixtureRequest) -> Iterator[FakeStoreMock | None]:
    """Answer API calls from recorded data when mocking is on."""
    if not settings.use_mock_api:
        yield None
        return
    mock = FakeStoreMock(BASE_URL)
    # Requesting requests_mock unconditionally would block every real call when mocking is off.
    mock.register(request.getfixturevalue("requests_mock"))
    yield mock


@pytest.fixture(scope="session")
def base_url() -> str:
    """Provide the base API URL from settings."""
    return BASE_URL


@pytest.fixture
def valid_credentials() -> dict:
    """Provide valid login credentials for FakeStore API."""
    return {"username": "mor_2314", "password": "83r5^_"}
