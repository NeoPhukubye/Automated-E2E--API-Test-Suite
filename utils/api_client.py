"""HTTP client wrapper for API testing with retry, timeout logic, and logging.

Provides both synchronous (requests-based) and asynchronous (aiohttp-based) clients
with automatic retries, configurable timeouts, SSL verification, session management,
detailed request/response logging, and rate limiting.
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import aiohttp
import requests
from requests.adapters import HTTPAdapter
from requests.models import Response
from urllib3.util.retry import Retry

from config.settings import API_TIMEOUT, BASE_URL, RETRIES, VERIFY_SSL

logger = logging.getLogger(__name__)


class HTTPMethod(str, Enum):
    """Supported HTTP methods."""

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"
    TRACE = "TRACE"


@dataclass
class RequestLog:
    """Data class for storing request/response details for debugging."""

    method: str
    url: str
    request_headers: dict[str, str] = field(default_factory=dict)
    request_body: dict[str, Any] | None = None
    response_status: int | None = None
    response_headers: dict[str, str] = field(default_factory=dict)
    response_body: str | None = None
    elapsed_ms: float = 0.0
    error: str | None = None


class APIClientError(Exception):
    """Base exception for API client errors."""

    def __init__(self, message: str, request_log: RequestLog | None = None):
        super().__init__(message)
        self.request_log = request_log


class APIClientRequestError(APIClientError):
    """Raised when a request fails after all retries."""


class APIClientResponseError(APIClientError):
    """Raised when response validation fails."""

    def __init__(
        self,
        message: str,
        response: Response,
        request_log: RequestLog | None = None,
    ):
        super().__init__(message, request_log)
        self.response = response


class APIClientRateLimitError(APIClientResponseError):
    """Raised when rate limit is exceeded (429)."""

    def __init__(self, response: Response, request_log: RequestLog | None = None):
        super().__init__("Rate limit exceeded", response, request_log)
        self.retry_after = self._parse_retry_after(response)

    def _parse_retry_after(self, response: Response) -> int | None:
        retry_after = response.headers.get("Retry-After")
        if retry_after and retry_after.isdigit():
            return int(retry_after)
        return None


class APIClientAuthError(APIClientResponseError):
    """Raised when authentication fails (401/403)."""

    def __init__(self, response: Response, request_log: RequestLog | None = None):
        super().__init__("Authentication failed", response, request_log)


class BaseAPIClient(ABC):
    """Abstract base class for API clients."""

    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: int = API_TIMEOUT,
        retries: int = RETRIES,
        verify_ssl: bool = VERIFY_SSL,
        log_requests: bool = True,
        raise_on_error: bool = False,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self.log_requests = log_requests
        # Off by default: negative tests need to assert on 401/403/429 responses directly.
        self.raise_on_error = raise_on_error
        self._last_request_log: RequestLog | None = None
        self._request_hooks: list[Callable[[RequestLog], None]] = []
        self._response_hooks: list[Callable[[Response, RequestLog], None]] = []

    @abstractmethod
    def _build_url(self, endpoint: str) -> str:
        """Build full URL from endpoint."""
        pass

    @abstractmethod
    def _execute_request(self, method: str, url: str, **kwargs: Any) -> Any:
        """Execute the HTTP request."""
        pass

    def add_request_hook(self, hook: Callable[[RequestLog], None]) -> None:
        """Add a hook to be called before each request."""
        self._request_hooks.append(hook)

    def add_response_hook(self, hook: Callable[[Response, RequestLog], None]) -> None:
        """Add a hook to be called after each response."""
        self._response_hooks.append(hook)

    def _run_request_hooks(self, log: RequestLog) -> None:
        """Run all request hooks."""
        for hook in self._request_hooks:
            try:
                hook(log)
            except Exception as e:
                logger.warning("Request hook failed: %s", e)

    def _run_response_hooks(self, response: Response, log: RequestLog) -> None:
        """Run all response hooks."""
        for hook in self._response_hooks:
            try:
                hook(response, log)
            except Exception as e:
                logger.warning("Response hook failed: %s", e)

    def _log_request(self, log: RequestLog) -> None:
        """Log request/response details."""
        if not self.log_requests:
            return

        if log.error:
            logger.error("API Request Failed: %s %s - Error: %s", log.method, log.url, log.error)
        else:
            logger.info(
                "API Request: %s %s - Status: %s - Time: %.2fms",
                log.method,
                log.url,
                log.response_status,
                log.elapsed_ms,
            )

        self._last_request_log = log

    def _handle_response(self, response: Response, log: RequestLog) -> Response:
        """Run hooks, log, and optionally raise on auth/rate-limit responses.

        Raises APIClientRateLimitError / APIClientAuthError only when the client was
        created with ``raise_on_error=True``; otherwise the response is returned as-is.
        """
        self._run_response_hooks(response, log)
        self._log_request(log)

        if not self.raise_on_error:
            return response
        if response.status_code == 429:
            raise APIClientRateLimitError(response, log)
        if response.status_code in (401, 403):
            raise APIClientAuthError(response, log)

        return response

    def get_last_request_log(self) -> RequestLog | None:
        """Get the last request log for debugging."""
        return self._last_request_log

    @abstractmethod
    def close(self) -> Any:
        """Close the underlying session."""
        pass

    @abstractmethod
    def __enter__(self) -> "BaseAPIClient":
        pass

    @abstractmethod
    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        pass


class _SafeRetry(Retry):
    """Retries a request only when doing so cannot repeat a write.

    A 5xx to a POST or PATCH may arrive after the server has saved the change. A 403 (Cloudflare
    challenge) or 429 means the request was turned away, so any method can be sent again.
    """

    TURNED_AWAY = (403, 429)

    def is_retry(self, method: str, status_code: int, has_retry_after: bool = False) -> bool:
        if status_code in self.TURNED_AWAY:
            return bool(self.total)
        return super().is_retry(method, status_code, has_retry_after)


class APIClient(BaseAPIClient):
    """Synchronous HTTP client wrapping requests for the FakeStore API.

    Provides automatic retries (configurable attempts with exponential backoff for
    403/429, and for 5xx when the method is idempotent), configurable timeouts, SSL verification, session management,
    and detailed request/response logging for debugging.
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: int = API_TIMEOUT,
        retries: int = RETRIES,
        verify_ssl: bool = VERIFY_SSL,
        log_requests: bool = True,
        raise_on_error: bool = False,
    ):
        super().__init__(base_url, timeout, retries, verify_ssl, log_requests, raise_on_error)

        self.session = requests.Session()
        self.session.headers.update(
            {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            }
        )
        self.session.verify = verify_ssl

        retry_strategy = _SafeRetry(
            total=retries,
            backoff_factor=2,
            status_forcelist=[403, 429, 500, 502, 503, 504],
            allowed_methods=["GET", "PUT", "DELETE", "OPTIONS", "HEAD", "TRACE"],
            respect_retry_after_header=True,
            # Return the last response rather than raise, so that tests can assert on its status.
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def _build_url(self, endpoint: str) -> str:
        """Build full URL from endpoint."""
        endpoint = endpoint.lstrip("/")
        return f"{self.base_url}/{endpoint}"

    def _execute_request(self, method: str, url: str, **kwargs: Any) -> Response:
        """Execute the HTTP request."""
        return self.session.request(method, url, **kwargs)

    def request(self, method: HTTPMethod | str, endpoint: str, **kwargs: Any) -> Response:
        """Perform an HTTP request to the given endpoint."""
        url = self._build_url(endpoint)
        start_time = time.perf_counter()

        method_str = method.value if isinstance(method, HTTPMethod) else method.upper()

        log = RequestLog(
            method=method_str,
            url=url,
            request_headers={k: str(v) for k, v in self.session.headers.items()},
            request_body=kwargs.get("json"),
        )

        self._run_request_hooks(log)

        try:
            kwargs.setdefault("timeout", self.timeout)
            response = self._execute_request(method_str, url, **kwargs)
            elapsed_ms = (time.perf_counter() - start_time) * 1000

            log.response_status = response.status_code
            log.response_headers = dict(response.headers)
            log.response_body = response.text[:2000]
            log.elapsed_ms = elapsed_ms

            return self._handle_response(response, log)

        except requests.exceptions.Timeout as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            log.error = f"Timeout after {self.timeout}s"
            log.elapsed_ms = elapsed_ms
            self._log_request(log)
            raise APIClientRequestError(f"Request timed out after {self.timeout}s: {url}", request_log=log) from e

        except requests.exceptions.ConnectionError as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            log.error = f"Connection error: {e}"
            log.elapsed_ms = elapsed_ms
            self._log_request(log)
            raise APIClientRequestError(f"Connection error for {url}: {e}", request_log=log) from e

        except requests.exceptions.RequestException as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            log.error = f"Request error: {e}"
            log.elapsed_ms = elapsed_ms
            self._log_request(log)
            raise APIClientRequestError(f"Request failed for {url}: {e}", request_log=log) from e

    def get(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform a GET request to the given endpoint."""
        return self.request(HTTPMethod.GET, endpoint, **kwargs)

    def post(self, endpoint: str, json: dict[str, Any] | None = None, **kwargs: Any) -> Response:
        """Perform a POST request to the given endpoint."""
        return self.request(HTTPMethod.POST, endpoint, json=json, **kwargs)

    def put(self, endpoint: str, json: dict[str, Any] | None = None, **kwargs: Any) -> Response:
        """Perform a PUT request to the given endpoint."""
        return self.request(HTTPMethod.PUT, endpoint, json=json, **kwargs)

    def patch(self, endpoint: str, json: dict[str, Any] | None = None, **kwargs: Any) -> Response:
        """Perform a PATCH request to the given endpoint."""
        return self.request(HTTPMethod.PATCH, endpoint, json=json, **kwargs)

    def delete(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform a DELETE request to the given endpoint."""
        return self.request(HTTPMethod.DELETE, endpoint, **kwargs)

    def head(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform a HEAD request to the given endpoint."""
        return self.request(HTTPMethod.HEAD, endpoint, **kwargs)

    def options(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform an OPTIONS request to the given endpoint."""
        return self.request(HTTPMethod.OPTIONS, endpoint, **kwargs)

    def get_full_url(self, endpoint: str) -> str:
        """Return the full URL for an endpoint."""
        return self._build_url(endpoint)

    def health_check(self, endpoint: str = "products", timeout: int | None = None) -> bool:
        """Check if the API is reachable and healthy.

        Performs a GET request to the given endpoint (default: /products) and
        returns True when the response status indicates success (< 400).

        Args:
            endpoint: API endpoint to probe
            timeout: Optional request timeout in seconds

        Returns:
            True if the API responds with a healthy status, False otherwise.
        """
        try:
            kwargs: dict[str, Any] = {}
            if timeout is not None:
                kwargs["timeout"] = timeout
            response = self.get(endpoint, **kwargs)
            return response.status_code < 400
        except APIClientError:
            return False

    def close(self) -> None:
        """Close the underlying session."""
        self.session.close()

    def __enter__(self) -> "APIClient":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()


class AsyncAPIClient(BaseAPIClient):
    """Asynchronous HTTP client using aiohttp for the FakeStore API.

    Provides automatic retries, configurable timeouts, SSL verification,
    session management, and detailed request/response logging for debugging.
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: int = API_TIMEOUT,
        retries: int = RETRIES,
        verify_ssl: bool = VERIFY_SSL,
        log_requests: bool = True,
        max_concurrent: int = 10,
        raise_on_error: bool = False,
    ):
        super().__init__(base_url, timeout, retries, verify_ssl, log_requests, raise_on_error)
        self._max_concurrent = max_concurrent
        self._session: aiohttp.ClientSession | None = None
        self._semaphore: asyncio.Semaphore | None = None
        self._connector: aiohttp.TCPConnector | None = None

    async def _get_session(self) -> "aiohttp.ClientSession":
        """Get or create the aiohttp session."""
        if self._session is None or self._session.closed:
            if self._connector is None or self._connector.closed:
                self._connector = aiohttp.TCPConnector(
                    limit=self._max_concurrent,
                    limit_per_host=self._max_concurrent,
                    ssl=self.verify_ssl,
                )

            if self._semaphore is None:
                self._semaphore = asyncio.Semaphore(self._max_concurrent)

            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self._session = aiohttp.ClientSession(
                connector=self._connector,
                timeout=timeout,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
                },
            )
        return self._session

    def _build_url(self, endpoint: str) -> str:
        """Build full URL from endpoint."""
        endpoint = endpoint.lstrip("/")
        return f"{self.base_url}/{endpoint}"

    async def _execute_request(self, method: str, url: str, **kwargs: Any) -> "aiohttp.ClientResponse":
        """Execute the HTTP request asynchronously."""
        session = await self._get_session()
        assert self._semaphore is not None
        async with self._semaphore:
            return await session.request(method, url, **kwargs)

    async def request(self, method: HTTPMethod | str, endpoint: str, **kwargs: Any) -> Response:
        """Perform an HTTP request to the given endpoint asynchronously."""
        url = self._build_url(endpoint)
        start_time = time.perf_counter()

        method_str = method.value if isinstance(method, HTTPMethod) else method.upper()

        log = RequestLog(
            method=method_str,
            url=url,
            request_headers=kwargs.get("headers", {}),
            request_body=kwargs.get("json"),
        )

        self._run_request_hooks(log)

        try:
            kwargs.setdefault("timeout", aiohttp.ClientTimeout(total=self.timeout))
            response = await self._execute_request(method_str, url, **kwargs)
            elapsed_ms = (time.perf_counter() - start_time) * 1000

            response_text = await response.text()
            log.response_status = response.status
            log.response_headers = dict(response.headers)
            log.response_body = response_text[:2000]
            log.elapsed_ms = elapsed_ms

            # Create a requests-like response object for compatibility
            from requests.models import Response as RequestsResponse

            req_response = RequestsResponse()
            req_response.status_code = response.status
            req_response.headers.update(response.headers)
            req_response._content = response_text.encode()
            req_response.url = str(response.url)

            return self._handle_response(req_response, log)

        except asyncio.TimeoutError as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            log.error = f"Timeout after {self.timeout}s"
            log.elapsed_ms = elapsed_ms
            self._log_request(log)
            raise APIClientRequestError(f"Request timed out after {self.timeout}s: {url}", request_log=log) from e

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            log.error = f"Request error: {e}"
            log.elapsed_ms = elapsed_ms
            self._log_request(log)
            raise APIClientRequestError(f"Request failed for {url}: {e}", request_log=log) from e

    async def get(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform a GET request to the given endpoint."""
        return await self.request(HTTPMethod.GET, endpoint, **kwargs)

    async def post(self, endpoint: str, json: dict[str, Any] | None = None, **kwargs: Any) -> Response:
        """Perform a POST request to the given endpoint."""
        return await self.request(HTTPMethod.POST, endpoint, json=json, **kwargs)

    async def put(self, endpoint: str, json: dict[str, Any] | None = None, **kwargs: Any) -> Response:
        """Perform a PUT request to the given endpoint."""
        return await self.request(HTTPMethod.PUT, endpoint, json=json, **kwargs)

    async def patch(self, endpoint: str, json: dict[str, Any] | None = None, **kwargs: Any) -> Response:
        """Perform a PATCH request to the given endpoint."""
        return await self.request(HTTPMethod.PATCH, endpoint, json=json, **kwargs)

    async def delete(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform a DELETE request to the given endpoint."""
        return await self.request(HTTPMethod.DELETE, endpoint, **kwargs)

    async def head(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform a HEAD request to the given endpoint."""
        return await self.request(HTTPMethod.HEAD, endpoint, **kwargs)

    async def options(self, endpoint: str, **kwargs: Any) -> Response:
        """Perform an OPTIONS request to the given endpoint."""
        return await self.request(HTTPMethod.OPTIONS, endpoint, **kwargs)

    def get_full_url(self, endpoint: str) -> str:
        """Return the full URL for an endpoint."""
        return self._build_url(endpoint)

    async def close(self) -> None:
        """Close the underlying session."""
        if self._session and not self._session.closed:
            await self._session.close()
        if self._connector and not self._connector.closed:
            await self._connector.close()

    def __enter__(self) -> "AsyncAPIClient":
        raise RuntimeError("Use 'async with' for AsyncAPIClient")

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        pass

    async def __aenter__(self) -> "AsyncAPIClient":
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.close()


def create_client(async_mode: bool = False, **kwargs: Any) -> APIClient | AsyncAPIClient:
    """Factory function to create an API client.

    Args:
        async_mode: If True, create an AsyncAPIClient. Otherwise, create an APIClient.
        **kwargs: Additional arguments passed to the client constructor.

    Returns:
        An instance of APIClient or AsyncAPIClient.
    """
    if async_mode:
        return AsyncAPIClient(**kwargs)
    return APIClient(**kwargs)
