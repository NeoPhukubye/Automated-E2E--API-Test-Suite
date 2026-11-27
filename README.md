# Automated E2E & API Test Suite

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
├── tests/
│   ├── conftest.py          # Root fixtures (API client, mocking, Allure hooks)
│   ├── api/                 # API test suite
│   └── e2e/                 # End-to-end UI test suite
│       └── conftest.py      # E2E fixtures (login/page objects, screenshots)
├── utils/                   # Shared utilities
│   ├── __init__.py
│   ├── api_client.py        # HTTP client with retry/timeout logic
│   ├── assertions.py        # Reusable assertion helpers
│   ├── schema_validator.py  # JSON Schema contracts
│   └── test_data.py         # Faker-based test data generator
├── .github/workflows/ci.yml # CI pipeline
├── pytest.ini               # Pytest configuration and markers
├── requirements.txt         # Python dependencies
└── .env.example             # Environment variable template
```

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
| `BROWSER` | `chromium` | Browser for Playwright |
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

## CI

The GitHub Actions workflow (`.github/workflows/ci.yml`) runs:
- **API tests** on Python 3.10, 3.11, and 3.12 with retries, coverage, JUnit, HTML, and Allure artifacts.
- **E2E tests** on Python 3.11 with Playwright Chromium and failure artifacts (reports/screenshots).

## Target Applications

| Application | URL | Usage |
|-------------|-----|-------|
| FakeStore API | https://fakestoreapi.com | API tests (products, carts, users, auth) |
| Sauce Demo | https://www.saucedemo.com | E2E browser tests |

