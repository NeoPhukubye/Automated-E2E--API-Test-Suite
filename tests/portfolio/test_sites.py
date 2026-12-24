"""Browser checks for every project deployed to GitHub Pages."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from urllib.parse import urlparse

import allure
import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Browser, Page, ViewportSize
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from portfolio.registry import load_registry

pytestmark = [pytest.mark.portfolio, pytest.mark.external, pytest.mark.e2e, allure.feature("Portfolio sites")]

LOOPBACK = {"localhost", "127.0.0.1", "0.0.0.0"}
MOBILE: ViewportSize = {"width": 390, "height": 844}


@dataclass
class Visit:
    page: Page
    status: int
    js_errors: list[str] = field(default_factory=list)
    broken_assets: list[str] = field(default_factory=list)
    loopback_calls: list[str] = field(default_factory=list)


@pytest.fixture(
    scope="module",
    params=[pytest.param(repo, marks=pytest.mark.xdist_group(repo)) for repo in load_registry().sites],
)
def visit(request: pytest.FixtureRequest, browser: Browser) -> Iterator[Visit]:
    """Load the site once and record everything that goes wrong while it renders."""
    url = load_registry().site_url(request.param)
    host = urlparse(url).hostname
    context = browser.new_context(viewport={"width": 1280, "height": 720})
    page = context.new_page()
    seen = Visit(page, 0)

    page.on("pageerror", lambda error: seen.js_errors.append(str(error)))
    page.on(
        "response",
        lambda r: (
            seen.broken_assets.append(f"{r.status} {r.url}")
            if r.status >= 400 and urlparse(r.url).hostname == host
            else None
        ),
    )
    page.on(
        "request",
        lambda r: seen.loopback_calls.append(r.url) if urlparse(r.url).hostname in LOOPBACK else None,
    )
    response = page.goto(url, wait_until="domcontentloaded")
    seen.status = response.status if response else 0
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except PlaywrightTimeout:
        pass  # Polling pages and slow third-party widgets never go idle; what has loaded so far is enough.
    yield seen
    context.close()


def settle_animations(page: Page) -> None:
    """Scroll through the page so entrance effects finish: text caught mid-fade reads as low contrast."""
    page.evaluate(
        """async () => {
            const pause = ms => new Promise(done => setTimeout(done, ms));
            for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight / 2) {
                scrollTo(0, y);
                await pause(100);
            }
            await pause(1000);
            scrollTo(0, 0);
        }"""
    )


@pytest.mark.smoke
def test_site_renders_content(visit: Visit) -> None:
    assert visit.status == 200
    assert visit.page.title().strip(), "page has no title"
    assert visit.page.locator("body").inner_text().strip(), "page rendered blank"


def test_no_uncaught_javascript_errors(visit: Visit) -> None:
    assert not visit.js_errors


def test_no_broken_assets(visit: Visit) -> None:
    assert not visit.broken_assets


def test_does_not_call_localhost(visit: Visit) -> None:
    """A deployed site calling localhost was built without its production API URL."""
    assert not visit.loopback_calls


def test_no_serious_accessibility_violations(visit: Visit) -> None:
    settle_animations(visit.page)
    violations = Axe().run(visit.page).response["violations"]
    serious = [
        f"{v['id']} ({v['impact']}, {len(v['nodes'])} elements): {v['help']}"
        for v in violations
        if v["impact"] in ("serious", "critical")
    ]
    assert not serious, "\n".join(serious)


def test_fits_mobile_screen(visit: Visit) -> None:
    original = visit.page.viewport_size
    visit.page.set_viewport_size(MOBILE)
    try:
        width = visit.page.evaluate("document.documentElement.scrollWidth")
    finally:
        if original:
            visit.page.set_viewport_size(original)
    assert width <= MOBILE["width"], f"page is {width}px wide on a {MOBILE['width']}px screen"
