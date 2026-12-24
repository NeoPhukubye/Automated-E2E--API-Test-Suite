"""Turn JUnit results into a Markdown table of projects and checks.

Usage: python -m portfolio.summary REPORT.xml [REPORT.xml ...]
"""

import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

Results = dict[str, dict[str, dict[str, str]]]

ICONS = {"passed": "✅", "failed": "❌", "skipped": "➖"}


def outcome(case: ET.Element) -> str:
    if case.find("failure") is not None or case.find("error") is not None:
        return "failed"
    return "skipped" if case.find("skipped") is not None else "passed"


def collect(reports: list[Path]) -> Results:
    """Group outcomes by test module, project and check."""
    modules: Results = defaultdict(lambda: defaultdict(dict))
    for report in reports:
        for case in ET.parse(report).iter("testcase"):
            match = re.fullmatch(r"test_(\w+)\[(.+?)(?:-chromium)?(?:@.+)?\](?:@.+)?", case.get("name", ""))
            if match:
                module = case.get("classname", "").rsplit(".", 1)[-1].removeprefix("test_")
                modules[module][match[2]][match[1].replace("_", " ")] = outcome(case)
    return modules


def render(reports: list[Path]) -> str:
    """Build one table per test module, with a row per project."""
    modules = collect(reports)
    lines = []
    for module, projects in sorted(modules.items()):
        checks = list(dict.fromkeys(check for results in projects.values() for check in results))
        failing = sum("failed" in results.values() for results in projects.values())
        title = module.replace("_", " ").capitalize()
        lines += [f"### {title}: {len(projects) - failing} of {len(projects)} projects healthy", ""]
        lines += [f"| Project | {' | '.join(checks)} |", "|---" * (len(checks) + 1) + "|"]
        for project, results in sorted(projects.items(), key=lambda p: p[0].lower()):
            lines.append(f"| {project} | {' | '.join(ICONS.get(results.get(c, ''), '') for c in checks)} |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.write(render([Path(arg) for arg in sys.argv[1:]]))
