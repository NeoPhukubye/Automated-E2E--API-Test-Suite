.PHONY: help test-unit test-portfolio install install-dev test test-api test-e2e test-smoke test-regression test-integration test-performance test-parallel lint format format-fix typecheck coverage security clean pre-commit-install pre-commit-run allure check ci docs

# Default target
help:
	@echo "Automated E2E & API Test Suite - Available targets:"
	@echo ""
	@echo "Installation:"
	@echo "  install           - Install production dependencies and Playwright browsers"
	@echo "  install-dev       - Install all dependencies (production + dev)"
	@echo ""
	@echo "Testing:"
	@echo "  test              - Run all tests (API + E2E)"
	@echo "  test-api          - Run API tests only (no browser required)"
	@echo "  test-e2e          - Run E2E tests only (requires Playwright)"
	@echo "  test-smoke        - Run smoke tests (quick sanity checks)"
	@echo "  test-regression   - Run full regression suite"
	@echo "  test-integration  - Run integration tests (cross-endpoint workflows)"
	@echo "  test-performance  - Run performance tests"
	@echo "  test-unit         - Run offline unit tests of the framework itself"
	@echo "  test-portfolio    - Test my GitHub projects (live sites and backends from source)"
	@echo "  test-parallel     - Run tests in parallel using pytest-xdist"
	@echo ""
	@echo "Code Quality:"
	@echo "  lint              - Run ruff linting"
	@echo "  format            - Check code formatting with ruff"
	@echo "  format-fix        - Auto-fix formatting issues with ruff"
	@echo "  typecheck         - Run mypy type checking"
	@echo "  security          - Run pip-audit security scan"
	@echo "  check             - Run all quality checks (lint + format + typecheck + security)"
	@echo ""
	@echo "Coverage & Reporting:"
	@echo "  coverage          - Run tests with coverage report (HTML + XML)"
	@echo "  allure            - Generate and serve Allure report"
	@echo "  docs              - Build documentation (if configured)"
	@echo ""
	@echo "CI/CD:"
	@echo "  ci                - Run full CI pipeline (check + test + coverage)"
	@echo ""
	@echo "Maintenance:"
	@echo "  clean             - Clean up generated files and caches"
	@echo "  pre-commit-install - Install pre-commit hooks"
	@echo "  pre-commit-run    - Run pre-commit hooks on all files"

# Installation
install:
	pip install -r requirements.txt
	python -m playwright install --with-deps chromium

install-dev:
	pip install -r requirements.txt -r requirements-dev.txt
	python -m playwright install --with-deps chromium

# Run all tests
test:
	pytest -v --tb=short --durations=10

# Run API tests only
test-api:
	pytest tests/api/ -v --tb=short --durations=10 -m "api"

# Run E2E tests only
test-e2e:
	pytest tests/e2e/ -v --tb=short --durations=10 -m "e2e"

# Run smoke tests
test-smoke:
	pytest -m "smoke" -v --tb=short

# Run regression suite
test-regression:
	pytest -m "regression" -v --tb=short --durations=10

# Run integration tests
test-integration:
	pytest -m "integration" -v --tb=short --durations=10

# Run performance tests
test-performance:
	pytest -m "performance" -v --tb=short --durations=10

# Run offline unit tests
test-unit:
	pytest tests/unit/ --tb=short

# Test the GitHub projects listed in portfolio/targets.yaml, then print a results table
test-portfolio:
	pytest tests/portfolio/ -n 3 --dist loadgroup --reruns 0 --junitxml=reports/portfolio.xml; \
	status=$$?; python -m portfolio.summary reports/portfolio.xml; exit $$status

# Run tests in parallel
test-parallel:
	pytest -n auto -v --tb=short --durations=10

# Run linting
lint:
	ruff check .

# Run formatting check
format:
	ruff format --check .

# Run formatting (fix)
format-fix:
	ruff format .

# Run type checking
typecheck:
	mypy .

# Run security audit
security:
	pip-audit --desc

# Run tests with coverage
coverage:
	pytest --cov=utils --cov=pages --cov=config --cov=portfolio \
		--cov-report=term-missing \
		--cov-report=html:reports/coverage-html \
		--cov-report=xml:reports/coverage.xml

# Generate and serve Allure report
allure:
	pytest --alluredir=allure-results
	allure serve allure-results

# Build documentation (placeholder)
docs:
	@echo "Documentation build not configured. Add sphinx to requirements-dev.txt to enable."

# Clean up generated files
clean:
	rm -rf __pycache__ .pytest_cache .coverage reports/coverage-html reports/coverage.xml
	rm -rf allure-results reports/*.html reports/*.xml reports/screenshots/*.png
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

# Install pre-commit hooks
pre-commit-install:
	pre-commit install

# Run pre-commit hooks on all files
pre-commit-run:
	pre-commit run --all-files

# Run all quality checks
check: lint format typecheck security

# Run full CI pipeline locally
ci: check test coverage

# Quick development cycle: format, lint, test
dev: format-fix lint test

# Run tests with specific marker and generate reports
test-report:
	pytest -v --tb=short --durations=10 \
		--junitxml=reports/junit.xml \
		--html=reports/report.html --self-contained-html

# Run only failed tests from last run (requires pytest-cache)
test-failed:
	pytest --last-failed -v --tb=short

# Run tests with verbose output and capture
test-verbose:
	pytest -v -s --tb=long --durations=20

# Watch mode for development (requires pytest-watch)
test-watch:
	ptw --clear --runner "pytest -v --tb=short" tests/