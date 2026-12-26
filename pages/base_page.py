"""Base page object providing shared browser interactions for E2E tests."""

import logging
from typing import Any, Literal

from playwright.sync_api import (
    Page,
)
from playwright.sync_api import (
    TimeoutError as PlaywrightTimeoutError,
)

from config.settings import SLOW_MO, TIMEOUT

logger = logging.getLogger(__name__)


class BasePage:
    """Base page object providing shared browser interactions."""

    DEFAULT_TIMEOUT = TIMEOUT * 1000  # Convert to milliseconds
    SLOW_MO = SLOW_MO

    def __init__(self, page: Page):
        self.page = page
        self._default_timeout = self.DEFAULT_TIMEOUT

    @property
    def default_timeout(self) -> int:
        """Get the default timeout in milliseconds."""
        return self._default_timeout

    @default_timeout.setter
    def default_timeout(self, value: int):
        """Set the default timeout in milliseconds."""
        self._default_timeout = value

    def navigate(
        self,
        path: str = "",
        wait_until: Literal["load", "domcontentloaded", "networkidle", "commit"] = "domcontentloaded",
        timeout: int | None = None,
    ) -> None:
        """Navigate to the given path and wait for the specified load state.

        Args:
            path: URL path to navigate to
            wait_until: Load state to wait for ('load', 'domcontentloaded', 'networkidle', 'commit')
            timeout: Optional timeout in milliseconds
        """
        timeout = timeout or self._default_timeout
        logger.info(f"Navigating to: {path} (wait_until={wait_until}, timeout={timeout}ms)")
        self.page.goto(path, wait_until=wait_until, timeout=timeout)

    def get_url(self) -> str:
        """Return the current page URL."""
        return self.page.url

    def wait_for_url(
        self,
        pattern: str,
        timeout: int | None = None,
        wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = "networkidle",
    ) -> None:
        """Wait for the URL to match a glob pattern."""
        timeout = timeout or self._default_timeout
        self.page.wait_for_url(pattern, timeout=timeout, wait_until=wait_until)

    def is_visible(self, selector: str, timeout: int | None = None) -> bool:
        """Check if an element is visible on the page."""
        try:
            return self.page.locator(selector).is_visible(timeout=timeout or self._default_timeout)
        except PlaywrightTimeoutError:
            return False

    def is_enabled(self, selector: str, timeout: int | None = None) -> bool:
        """Check if an element is enabled."""
        try:
            return self.page.locator(selector).is_enabled(timeout=timeout or self._default_timeout)
        except PlaywrightTimeoutError:
            return False

    def is_checked(self, selector: str, timeout: int | None = None) -> bool:
        """Check if a checkbox/radio is checked."""
        try:
            return self.page.locator(selector).is_checked(timeout=timeout or self._default_timeout)
        except PlaywrightTimeoutError:
            return False

    def get_text(self, selector: str, timeout: int | None = None) -> str:
        """Get the text content of an element."""
        try:
            return self.page.locator(selector).text_content(timeout=timeout or self._default_timeout) or ""
        except PlaywrightTimeoutError:
            return ""

    def get_attribute(self, selector: str, attribute: str, timeout: int | None = None) -> str | None:
        """Get the value of an attribute on an element."""
        try:
            return self.page.locator(selector).get_attribute(attribute, timeout=timeout or self._default_timeout)
        except PlaywrightTimeoutError:
            return None

    def click(self, selector: str, timeout: int | None = None, force: bool = False):
        """Click an element by selector, waiting for visibility first."""
        timeout = timeout or self._default_timeout
        locator = self.page.locator(selector)
        locator.wait_for(state="visible", timeout=timeout)
        locator.click(timeout=timeout, force=force)

    def fill(self, selector: str, value: str, timeout: int | None = None):
        """Fill an input field with a value, waiting for visibility first."""
        timeout = timeout or self._default_timeout
        locator = self.page.locator(selector)
        locator.wait_for(state="visible", timeout=timeout)
        locator.fill(value, timeout=timeout)

    def press(self, selector: str, key: str, timeout: int | None = None):
        """Press a keyboard key on an element."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).press(key, timeout=timeout)

    def hover(self, selector: str, timeout: int | None = None):
        """Hover over an element."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).hover(timeout=timeout)

    def select_option(self, selector: str, value: str, timeout: int | None = None):
        """Select an option from a dropdown."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).select_option(value, timeout=timeout)

    def check(self, selector: str, timeout: int | None = None):
        """Check a checkbox."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).check(timeout=timeout)

    def uncheck(self, selector: str, timeout: int | None = None):
        """Uncheck a checkbox."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).uncheck(timeout=timeout)

    def reload(
        self,
        wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = "networkidle",
        timeout: int | None = None,
    ) -> None:
        """Reload the current page."""
        timeout = timeout or self._default_timeout
        self.page.reload(wait_until=wait_until, timeout=timeout)

    def go_back(
        self,
        wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = "networkidle",
        timeout: int | None = None,
    ) -> None:
        """Navigate back in browser history."""
        timeout = timeout or self._default_timeout
        self.page.go_back(wait_until=wait_until, timeout=timeout)

    def go_forward(
        self,
        wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = "networkidle",
        timeout: int | None = None,
    ) -> None:
        """Navigate forward in browser history."""
        timeout = timeout or self._default_timeout
        self.page.go_forward(wait_until=wait_until, timeout=timeout)

    def screenshot(self, path: str | None = None, full_page: bool = True) -> Any:
        """Take a screenshot of the current page."""
        return self.page.screenshot(path=path, full_page=full_page)

    def clear(self, selector: str, timeout: int | None = None):
        """Clear an input field."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).clear(timeout=timeout)

    def wait_for_function(self, function: str, timeout: int | None = None) -> None:
        """Wait for a JavaScript function to return truthy value."""
        timeout = timeout or self._default_timeout
        self.page.wait_for_function(function, timeout=timeout)

    def evaluate(self, expression: str, *args) -> Any:
        """Evaluate a JavaScript expression in the page context."""
        return self.page.evaluate(expression, *args)

    def evaluate_handle(self, expression: str, *args) -> Any:
        """Evaluate a JavaScript expression and return a JSHandle."""
        return self.page.evaluate_handle(expression, *args)

    # wait_for_response and wait_for_request are not available on Page in current Playwright version
    # They are available on page.context.request or page.context

    def clear_cookies(self):
        """Clear all cookies in the current context."""
        self.page.context.clear_cookies()

    def focus(self, selector: str, timeout: int | None = None) -> None:
        """Focus an element."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).focus(timeout=timeout)

    def blur(self, selector: str, timeout: int | None = None) -> None:
        """Blur an element."""
        timeout = timeout or self._default_timeout
        self.page.locator(selector).blur(timeout=timeout)

    def set_viewport_size(self, width: int, height: int) -> None:
        """Set the viewport size."""
        self.page.set_viewport_size({"width": width, "height": height})
