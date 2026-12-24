"""Offline tests for the results table."""

from pathlib import Path

from portfolio.summary import render

REPORT = """<testsuites><testsuite>
<testcase classname="tests.portfolio.test_sites" name="test_fits[my-app-chromium]"/>
<testcase classname="tests.portfolio.test_sites" name="test_loads[my-app-chromium]@my-app"><error/></testcase>
<testcase classname="tests.portfolio.test_services" name="test_boots[Api]"/>
<testcase classname="tests.portfolio.test_services" name="test_health[Api]"><skipped/></testcase>
<testcase classname="tests.portfolio.test_registry" name="test_covers"/>
</testsuite></testsuites>"""


def test_renders_one_row_per_project(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(REPORT)

    table = render([report])

    assert "Services: 1 of 1 projects healthy" in table
    assert "| Api | ✅ | ➖ |" in table
    assert "Sites: 0 of 1 projects healthy" in table
    assert "| my-app | ✅ | ❌ |" in table
