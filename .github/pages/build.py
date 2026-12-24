"""Build the GitHub Pages site from downloaded CI artifacts.

Usage: python build.py ARTIFACTS_DIR SITE_DIR
"""

import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from portfolio.summary import collect  # noqa: E402

REPO = os.environ.get("GITHUB_REPOSITORY", "NeoPhukubye/Automated-E2E--API-Test-Suite")
REPO_URL = f"https://github.com/{REPO}"

# (name, description, JUnit file, HTML report)
SUITES = [
    ("E2E", "Sauce Demo in Chromium", "e2e-junit/e2e-junit.xml", "e2e-report/e2e-report.html"),
    *(
        ("API", f"Python {v}", f"api-junit-{v}/api-junit-{v}.xml", f"api-report-{v}/api-report-{v}.html")
        for v in ("3.12", "3.11", "3.10")
    ),
]
OWNER = REPO.split("/")[0]
# (test module, heading, column label)
GROUPS = [
    ("sites", "Live sites", "Site"),
    ("services", "Backends", "Backend"),
    ("own_suites", "Own tests", "Own tests"),
]
CHECKS = {
    "site renders content": "Page renders",
    "no uncaught javascript errors": "No JavaScript errors",
    "no broken assets": "No broken requests",
    "does not call localhost": "No calls to localhost",
    "no serious accessibility violations": "Accessible",
    "fits mobile screen": "Fits a phone screen",
    "boots": "Installs and starts",
    "health": "Health check",
    "listed endpoints respond": "Endpoints respond",
    "get operations honour contract": "GET responses match the API spec",
    "malformed json is rejected": "Rejects malformed JSON",
    "cors does not trust any origin with credentials": "Safe CORS policy",
    "own tests pass": "Test suite passes",
}
BACK_LINK = (
    '<p style="margin:0;padding:10px 16px;font:14px system-ui,sans-serif">'
    '<a href="../index.html" style="color:inherit;text-decoration:underline">All reports</a></p>'
)


def humanize(name: str) -> str:
    """Turn 'test_add_item[chromium]' into 'Add item'."""
    base, _, param = name.partition("[")
    text = base.removeprefix("test_").replace("_", " ")
    param = re.sub(r"^chromium-?", "", param.removesuffix("]"))
    text = text[:1].upper() + text[1:]
    return f"{text} ({param})" if param else text


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def render_areas(title: str, junit: Path) -> str:
    areas: dict[str, list[str]] = defaultdict(list)
    for case in ET.parse(junit).iter("testcase"):
        module = next(p for p in case.get("classname", "").split(".") if p.startswith("test_"))
        areas[humanize(module)].append(humanize(case.get("name", "")))
    items = "".join(
        f'<details><summary>{escape(area)} <span class="num">{len(tests)}</span></summary>'
        f"<ul>{''.join(f'<li>{escape(test)}</li>' for test in tests)}</ul></details>"
        for area, tests in sorted(areas.items())
    )
    return f'<section><h3>{title}</h3><div class="panel">{items}</div></section>'


def render_suites(artifacts: Path) -> tuple[str, int, int]:
    rows, total, failed = [], 0, 0
    for name, description, junit, report in SUITES:
        suites = list(ET.parse(artifacts / junit).iter("testsuite"))
        tests = sum(int(s.get("tests", 0)) for s in suites)
        bad = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
        skipped = sum(int(s.get("skipped", 0)) for s in suites)
        seconds = sum(float(s.get("time", 0)) for s in suites)
        total += tests - skipped
        failed += bad
        result = f'<span class="failed">{bad} failed</span>' if bad else ""
        result = result or f'<span class="passed">{tests - skipped} passed</span>'
        if skipped:
            result += f' <span class="muted">{skipped} skipped</span>'
        rows.append(
            f'<a class="suite" href="{report}"><span><strong>{name}</strong>'
            f'<span class="muted">{description}</span></span><span class="num">{result}</span>'
            f'<span class="num muted">{seconds:.1f} s</span><span class="open">Open report</span></a>'
        )
    return "".join(rows), total, failed


def render_coverage(xml: Path) -> tuple[str, str]:
    root = ET.parse(xml).getroot()
    # The XML names files relative to their source folder, so find the folder in the checkout.
    sources = [Path(s.text or "").name for s in root.iter("source")]
    files = []
    for cls in root.iter("class"):
        lines = cls.findall("lines/line")
        name = cls.get("filename", "")
        if lines and not name.endswith("__init__.py"):
            folder = next((s for s in sources if (ROOT / s / name).is_file()), "")
            covered = sum(line.get("hits") != "0" for line in lines)
            files.append((100 * covered / len(lines), str(Path(folder, name))))
    rows = "".join(
        f'<div class="file"><code>{escape(name)}</code>'
        f'<div class="track"><div class="fill" style="width:{pct:.0f}%"></div></div>'
        f'<span class="num">{pct:.0f}%</span></div>'
        for pct, name in sorted(files)
    )
    return rows, f"{100 * float(root.get('line-rate', 0)):.0f}"


def render_portfolio(reports: list[Path]) -> tuple[str, str]:
    """Return the headline and the overview and project list, or empty strings without results."""
    results = collect(reports)
    names = sorted({name for module, *_ in GROUPS for name in results.get(module, {})}, key=str.lower)
    if not names:
        return "", ""

    bars = []
    for module, heading, _ in GROUPS:
        projects = results.get(module, {})
        broken = {name for name, checks in projects.items() if "failed" in checks.values()}
        cells = "".join(
            f'<i class="{"bad" if name in broken else "ok"}"></i>' for name in sorted(projects, key=broken.__contains__)
        )
        bars.append(
            f'<div class="figure"><h2>{heading}</h2>'
            f"<p><strong>{len(projects) - len(broken)}</strong> of {len(projects)} pass</p>"
            f'<div class="cells" aria-hidden="true">{cells}</div></div>'
        )

    rows, healthy = [], 0
    for name in names:
        cells, details, failures = "", "", 0
        for module, _, label in GROUPS:
            checks = {c: o for c, o in results.get(module, {}).get(name, {}).items() if o != "skipped"}
            bad = sum(o == "failed" for o in checks.values())
            failures += bad
            if bad:
                state, text = "bad", f"{bad} failed" if len(checks) > 1 else "Failed"
            else:
                state, text = ("ok", "Passed") if checks else ("none", "Not tested")
            cells += f'<span class="cell {state}"><span class="label">{label}</span>{text}</span>'
            if checks:
                items = "".join(
                    f'<li class="{"bad" if o == "failed" else "ok"}">{escape(CHECKS.get(c, c.capitalize()))}'
                    f"{' <b>Failed</b>' if o == 'failed' else ''}</li>"
                    for c, o in checks.items()
                )
                details += f"<div><h3>{label}</h3><ul>{items}</ul></div>"
        healthy += not failures
        links = f'<a href="https://github.com/{OWNER}/{escape(name)}">Source code</a>'
        if name in results.get("sites", {}):
            links += f'<a href="https://{OWNER.lower()}.github.io/{escape(name)}/">Live site</a>'
        rows.append(
            f'<details class="project" data-name="{escape(name.lower())}" data-state="{"bad" if failures else "ok"}">'
            f'<summary><span class="name">{escape(name)}</span>{cells}</summary>'
            f'<div class="checks">{details}</div><p class="links">{links}</p></details>'
        )

    tested = max(s.get("timestamp", "")[:10] for r in reports for s in ET.parse(r).iter("testsuite"))
    when = f"{datetime.fromisoformat(tested):%d %B %Y}".lstrip("0") if tested else "the last run"
    template = Template(Path(__file__).with_name("portfolio.html").read_text(encoding="utf-8"))
    section = template.substitute(
        figures="".join(bars),
        rows="".join(rows),
        count=len(names),
        failing=len(names) - healthy,
        healthy=healthy,
        when=when,
    )
    return f"{healthy} of {plural(len(names), 'project')} pass every check", section


def render_run_info() -> str:
    built = f"{datetime.now(timezone.utc):%d %B %Y, %H:%M} UTC"
    sha, run_id = os.environ.get("GITHUB_SHA"), os.environ.get("GITHUB_RUN_ID")
    if not (sha and run_id):
        return f"Published {built}"
    return (
        f'Published {built} from commit <a href="{REPO_URL}/commit/{sha}">{sha[:7]}</a>. '
        f'<a href="{REPO_URL}/actions/runs/{run_id}">View the CI run</a>'
    )


def main(artifacts: Path, site: Path) -> None:
    site.mkdir(parents=True, exist_ok=True)
    for report in artifacts.glob("*-report*"):
        shutil.copytree(report, site / report.name, dirs_exist_ok=True)
    for page in [*(suite[3] for suite in SUITES), "coverage-report/index.html"]:
        path = site / page
        html = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r"<body[^>]*>", lambda m: m[0] + BACK_LINK, html, count=1), encoding="utf-8")

    suites, total, failed = render_suites(artifacts)
    coverage_files, coverage_total = render_coverage(artifacts / "coverage-xml/coverage.xml")
    headline, portfolio = render_portfolio(sorted(artifacts.glob("portfolio-*/*.xml")))
    template = Template(Path(__file__).with_name("index.html").read_text(encoding="utf-8"))
    page_html = template.substitute(
        state="bad" if failed else "ok",
        verdict=f"{plural(failed, 'test')} failed" if failed else f"All {total} test runs passed",
        headline=headline or "Automated E2E &amp; API tests",
        portfolio=portfolio,
        projects_link='<a href="#projects">Projects</a>' if portfolio else "",
        run_info=render_run_info(),
        suites=suites,
        coverage_total=coverage_total,
        coverage_files=coverage_files,
        areas=render_areas("E2E", artifacts / SUITES[0][2]) + render_areas("API", artifacts / SUITES[1][2]),
        repo_url=REPO_URL,
    )
    (site / "index.html").write_text(page_html, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
