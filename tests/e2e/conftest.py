"""E2E test fixtures for Sauce Demo browser tests."""

from pathlib import Path

import allure
import pytest

from pages.home_page import HomePage
from pages.login_page import LoginPage

STANDARD_USER = "standard_user"
STANDARD_PASSWORD = "secret_sauce"
LOCKED_USER = "locked_out_user"
PROBLEM_USER = "problem_user"
PERFORMANCE_GLITCH_USER = "performance_glitch_user"
ERROR_USER = "error_user"
VISUAL_USER = "visual_user"


@pytest.fixture()
def login_page(page):
    """Provide a LoginPage instance."""
    return LoginPage(page)


@pytest.fixture()
def logged_in_page(page):
    """Provide a page that is already logged in as standard_user."""
    login = LoginPage(page)
    login.navigate()
    login.login(STANDARD_USER, STANDARD_PASSWORD)
    page.wait_for_url("**/inventory.html")
    HomePage(page).wait_until_ready()
    return page


@pytest.fixture()
def logged_in_problem_user(page):
    """Provide a page logged in as problem_user (has UI bugs)."""
    login = LoginPage(page)
    login.navigate()
    login.login(PROBLEM_USER, STANDARD_PASSWORD)
    page.wait_for_url("**/inventory.html")
    HomePage(page).wait_until_ready()
    return page


@pytest.fixture()
def logged_in_performance_glitch_user(page):
    """Provide a page logged in as performance_glitch_user (slow)."""
    login = LoginPage(page)
    login.navigate()
    login.login(PERFORMANCE_GLITCH_USER, STANDARD_PASSWORD)
    page.wait_for_url("**/inventory.html")
    HomePage(page).wait_until_ready()
    return page


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Capture screenshot on test failure and attach to Allure report."""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        page = (
            item.funcargs.get("page")
            or item.funcargs.get("logged_in_page")
            or item.funcargs.get("logged_in_problem_user")
            or item.funcargs.get("logged_in_performance_glitch_user")
        )
        if page:
            screenshot_dir = Path("reports/screenshots")
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            screenshot_path = screenshot_dir / f"{item.nodeid.replace('::', '_').replace('/', '_')}.png"
            page.screenshot(path=str(screenshot_path))
            allure.attach.file(
                screenshot_path,
                name="failure_screenshot",
                attachment_type=allure.attachment_type.PNG,
            )
