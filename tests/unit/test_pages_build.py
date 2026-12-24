"""Offline tests for the portfolio section of the report site."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

BUILD = Path(__file__).resolve().parents[2] / ".github" / "pages" / "build.py"
REPORT = """<testsuites><testsuite timestamp="2026-01-05T08:00:00">
<testcase classname="tests.portfolio.test_sites" name="test_fits_mobile_screen[good-chromium]"/>
<testcase classname="tests.portfolio.test_sites" name="test_fits_mobile_screen[wide-chromium]"><failure/></testcase>
<testcase classname="tests.portfolio.test_services" name="test_boots[good]"/>
<testcase classname="tests.portfolio.test_services" name="test_health[good]"><skipped/></testcase>
<testcase classname="tests.portfolio.test_own_suites" name="test_own_tests_pass[&lt;b&gt;]"><failure/></testcase>
</testsuite></testsuites>"""


@pytest.fixture(scope="module")
def build() -> ModuleType:
    spec = importlib.util.spec_from_file_location("pages_build", BUILD)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_without_results_the_section_is_left_out(build: ModuleType) -> None:
    assert build.render_portfolio([]) == ("", "")


def test_lists_every_project_with_its_outcome(build: ModuleType, tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(REPORT)

    headline, section = build.render_portfolio([report])

    assert headline == "1 of 3 projects pass every check"
    assert 'data-name="good" data-state="ok"' in section
    assert 'data-name="wide" data-state="bad"' in section
    assert "Fits a phone screen <b>Failed</b>" in section
    assert "Health check" not in section, "skipped checks are not results"
    assert "last checked on 5 January 2026" in section
    assert '<span class="name">&lt;b&gt;</span>' in section
