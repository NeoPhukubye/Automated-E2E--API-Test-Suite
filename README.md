# Automated E2E & API Test Suite

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![Pytest](https://img.shields.io/badge/pytest-8.3.5-green)](https://pytest.org/)
[![Playwright](https://img.shields.io/badge/playwright-1.64.0-blue)](https://playwright.dev/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![CI Status](https://github.com/NeoPhukubye/Automated-E2E--API-Test-Suite/actions/workflows/ci.yml/badge.svg)](https://github.com/NeoPhukubye/Automated-E2E--API-Test-Suite/actions)
[![Coverage](https://img.shields.io/badge/coverage-80%25%2B-brightgreen)](https://github.com/NeoPhukubye/Automated-E2E--API-Test-Suite/actions)
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Type Checked: MyPy](https://img.shields.io/badge/type%20checked-mypy-blue.svg)](https://mypy-lang.org/)
[![Security: pip-audit](https://img.shields.io/badge/security-pip--audit-red)](https://github.com/pypa/pip-audit)

Comprehensive automated test framework for the [FakeStore API](https://fakestoreapi.com) and [Sauce Demo](https://www.saucedemo.com) web application.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.10+ |
| Test Framework | Pytest |
| API Testing | Requests + JSON Schema validation |
| E2E Testing | Playwright (Chromium) |
| CI/CD | GitHub Actions |
| Reporting | Allure + pytest-html |
| Coverage | pytest-cov |
| Data Generation | Faker |
| Linting | Ruff |
| Type Checking | MyPy |
| Security | pip-audit |

## Project Structure

```text
├── config/                  # Configuration and environment settings
│   ├── __init__.py
│   └── settings.py
├── pages/                   # Page Object Models for E2E tests
│   ├── __init__.py
│   ├── base_page.py
│   ├── login_page.py
│   ├── home_page.py
│   ├── product_page.py
│   ├── cart_page.py
│   └── checkout_page.py
├── portfolio/               # Tests for my own GitHub projects
│   ├── targets.yaml         # Which projects to test, and how to start them
│   ├── registry.py          # Typed, validated access to targets.yaml
│   ├── runner.py            # Clones, installs and boots a backend in isolation
│   ├── contract.py          # OpenAPI-driven requests and schema checks
│   └── summary.py           # JUnit results to Markdown table
├── tests/
│   ├── portfolio/           # Live-site and backend tests (opt-in)
│   ├── unit/                # Offline tests of the portfolio code
│   ├── conftest.py          # Root fixtures (API client, mocking, Allure hooks)
│   ├── api/                 # API test suite
│   │   ├── __init__.py
│   │   ├── test_auth.py
│   │   ├── test_carts.py
│   │   ├── test_products.py
│   │   ├── test_users.py
│   │   ├── test_pagination.py
│   │   ├── test_negative.py
│   │   ├── test_performance.py
│   │   ├── test_integration.py
│   │   ├── test_data_consistency.py
│   │   ├── test_response_metadata.py
│   │   ├── test_error_responses.py
│   │   ├── test_token.py
│   │   └── test_carts_edge_cases.py
│   └── e2e/                 # End-to-end UI test suite
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_login.py
│       ├── test_cart_flow.py
│       ├── test_checkout_flow.py
│       ├── test_checkout_validation.py
│       ├── test_navigation.py
│       ├── test_navigation_enhanced.py
│       ├── test_product_browsing.py
│       ├── test_product_detail.py
│       ├── test_responsive.py
│       ├── test_sorting_and_filters.py
│       └── test_user_variants.py
├── utils/                   # Shared utilities
│   ├── __init__.py
│   ├── api_client.py        # HTTP client with retry/timeout logic
│   ├── assertions.py        # Reusable assertion helpers
│   ├── schema_validator.py  # JSON Schema contracts
│   └── test_data.py         # Faker-based test data generator
├── .github/workflows/ci.yml # CI pipeline
├── pytest.ini               # Pytest configuration and markers
├── requirements.txt         # Python dependencies
├── requirements-dev.txt     # Development dependencies
├── Makefile                 # Common development tasks
├── .pre-commit-config.yaml  # Pre-commit hooks
├── .editorconfig            # Editor configuration
├── .env.example             # Environment variable template
└── LICENSE                  # MIT License
```

## Portfolio Testing

Besides the two demo targets, the suite tests my own GitHub projects. [`portfolio/targets.yaml`](portfolio/targets.yaml) lists them in three groups:

- **Sites** are deployed to GitHub Pages. Each one is opened in Chromium and checked for blank pages, uncaught JavaScript errors, broken assets, calls to `localhost`, serious accessibility violations (axe-core) and mobile overflow.
- **Services** are backends. Each one is cloned, installed into its own virtualenv and booted with a clean environment. The tests then read its OpenAPI document and check that no `GET` crashes, successful responses match their documented schemas, malformed JSON is rejected, and CORS does not trust every origin with credentials.
- **Suites** are the projects' own tests, run from a fresh clone: pytest, or another `command` for other stacks.

A project can be in more than one group. Forks are not tested. Private repositories are tested only on machines that list them in `portfolio/targets.private.yaml`. That file is git-ignored so their names stay out of this public repository. It takes `services` and `suites` in the same format, and clones over SSH.

```bash
make test-portfolio                                        # everything, then a results table
pytest tests/portfolio -k "[Mukuru]"                        # one project's backend and own tests
```

This needs [uv](https://docs.astral.sh/uv/), plus Docker for projects that need a database and Node.js for those written in it. Plain `pytest` skips these tests, because they depend on other repositories. The [Portfolio workflow](.github/workflows/portfolio.yml) runs them every Monday writes the results table to the run summary, and updates the [report site](https://neophukubye.github.io/Automated-E2E--API-Test-Suite/).

To add a project, add it to `targets.yaml`. A test fails if a public repository is missing from that file, so new projects cannot go untested by accident.

## Setup

```bash
# Clone the repository
git clone https://github.com/NeoPhukubye/Automated-E2E--API-Test-Suite.git
cd Automated-E2E--API-Test-Suite

# Create virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Install Playwright browser (required for E2E tests)
python -m playwright install --with-deps chromium

# Configure environment
cp .env.example .env
```

## Configuration

Settings are loaded from environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `BASE_URL` | `https://fakestoreapi.com` | Base URL for API tests |
| `UI_BASE_URL` | `https://www.saucedemo.com` | Base URL for E2E tests |
| `HEADLESS` | `true` | Run browser in headless mode |
| `BROWSER` | `chromium` | Browser for Playwright (chromium, firefox, webkit) |
| `TIMEOUT` | `30` | Default timeout (seconds) |
| `RETRIES` | `3` | Retry attempts for retryable API responses |
| `VIEWPORT_WIDTH` | `1280` | Browser viewport width |
| `VIEWPORT_HEIGHT` | `720` | Browser viewport height |
| `SLOW_MO` | `0` | Slow down Playwright actions (ms) |
| `API_TIMEOUT` | `30` | API request timeout (seconds) |
| `VERIFY_SSL` | `true` | Verify SSL certificates for API requests |
| `MOCK_API` | *(unset)* | Set to `true` to mock API calls using local fixtures |

## Running Tests

```bash
# Full suite
pytest

# API tests only
pytest tests/api/ -m api

# E2E tests only
pytest tests/e2e/ -m e2e

# By marker
pytest -m smoke
pytest -m integration
pytest -m performance
pytest -m regression

# Specific test
pytest tests/api/test_auth.py

# Parallel execution
pytest -n auto

# With coverage
pytest --cov=utils --cov=pages --cov=config --cov-report=term-missing --cov-report=html:reports/coverage-html
```

### Mocked API Mode

`tests/conftest.py` auto-enables API mocking in CI (`CI`/`GITHUB_ACTIONS`).  
For local runs without external network access, enable mocks explicitly:

```bash
MOCK_API=true pytest tests/api/
```

## Coverage and Reports

```bash
# Coverage (terminal + HTML)
pytest --cov=utils --cov=pages --cov=config --cov-report=term-missing --cov-report=html:reports/coverage-html

# Allure results
pytest --alluredir=allure-results
# allure serve allure-results

# HTML report
pytest --html=reports/report.html --self-contained-html
```

After every passing CI run on `main`, the reports are published to [GitHub Pages](https://neophukubye.github.io/Automated-E2E--API-Test-Suite/).

## Test Markers

| Marker | Description |
|--------|-------------|
| `api` | API-level tests |
| `e2e` | End-to-end UI tests |
| `smoke` | Quick sanity checks |
| `regression` | Broader regression suite |
| `integration` | Multi-step/cross-endpoint workflows |
| `performance` | Response time and performance checks |
| `external` | Tests requiring real external network access |
| `slow` | Slow running tests (>5s) |
| `serial` | Tests that must run serially |

## CI

The GitHub Actions workflow (`.github/workflows/ci.yml`) runs:
- **Lint & Type Check**: Ruff + MyPy on Python 3.12
- **API Tests**: Matrix across Python 3.10, 3.11, 3.12 with retries, coverage, JUnit, HTML, and Allure artifacts
- **E2E Tests**: Playwright Chromium on Python 3.12 with failure artifacts (reports/screenshots)
- **Coverage**: Coverage reports (HTML + XML) with 7-day retention

All jobs upload artifacts with 7-day retention.

## Target Applications

| Application | URL | Usage |
|-------------|-----|-------|
| FakeStore API | https://fakestoreapi.com | API tests (products, carts, users, auth) |
| Sauce Demo | https://www.saucedemo.com | E2E browser tests |

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Run quality checks: `make check`
5. Run tests: `make test`
6. Commit your changes: `git commit -m 'Add amazing feature'`
7. Push to the branch: `git push origin feature/amazing-feature`
8. Open a Pull Request

### Development Workflow

```bash
# Install pre-commit hooks
make pre-commit-install

# Run all quality checks
make check

# Run tests with coverage
make coverage

# Generate Allure report
make allure
```

### Code Style

- Formatting: Ruff (line length 120)
- Linting: Ruff with strict rules
- Type Checking: MyPy (strict mode for source code)
- Security: pip-audit for vulnerability scanning

## License

Distributed under the MIT License. See `LICENSE` for more information.

## Contact

Neo Phukubye - nephujhb025@student.wethinkcode.co.za

Project Link: https://github.com/NeoPhukubye/Automated-E2E--API-Test-Suite