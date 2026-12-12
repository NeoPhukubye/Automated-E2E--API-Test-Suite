"""Configuration and environment settings for the test suite using Pydantic."""

import os
import warnings
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        validate_default=True,
    )

    # API Configuration
    BASE_URL: str = Field(
        default="https://fakestoreapi.com",
        description="Base URL for API tests",
    )
    UI_BASE_URL: str = Field(
        default="https://www.saucedemo.com",
        description="Base URL for E2E tests",
    )

    # Browser Configuration
    HEADLESS: bool = Field(
        default=True,
        description="Run browser in headless mode",
    )
    BROWSER: Literal["chromium", "firefox", "webkit"] = Field(
        default="chromium",
        description="Browser to use for E2E tests",
    )
    TIMEOUT: int = Field(
        default=30,
        ge=1,
        le=300,
        description="Default timeout in seconds for E2E tests",
    )
    VIEWPORT_WIDTH: int = Field(
        default=1280,
        ge=320,
        le=3840,
        description="Browser viewport width",
    )
    VIEWPORT_HEIGHT: int = Field(
        default=720,
        ge=240,
        le=2160,
        description="Browser viewport height",
    )
    SLOW_MO: int = Field(
        default=0,
        ge=0,
        le=5000,
        description="Slow down Playwright operations by N ms (debugging)",
    )

    # API Configuration
    API_TIMEOUT: int = Field(
        default=30,
        ge=1,
        le=120,
        description="API request timeout in seconds",
    )
    RETRIES: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Number of retry attempts for failed requests",
    )
    VERIFY_SSL: bool = Field(
        default=True,
        description="Verify SSL certificates for API requests",
    )

    # Test Configuration
    MOCK_API: bool = Field(
        default=False,
        description="Enable API mocking for CI environments",
    )
    PARALLEL_WORKERS: int = Field(
        default=4,
        ge=1,
        le=32,
        description="Number of parallel workers for test execution",
    )
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="Logging level",
    )

    # Allure Reporting
    ALLURE_RESULTS_DIR: str = Field(
        default="allure-results",
        description="Directory for Allure results",
    )
    ALLURE_CLEAN: bool = Field(
        default=True,
        description="Clean Allure results directory before run",
    )

    # Coverage
    COVERAGE_THRESHOLD: int = Field(
        default=80,
        ge=0,
        le=100,
        description="Minimum coverage percentage threshold",
    )

    # Environment detection
    CI: bool = Field(
        default=False,
        description="Running in CI environment",
    )
    GITHUB_ACTIONS: bool = Field(
        default=False,
        description="Running in GitHub Actions",
    )

    @field_validator("BASE_URL", "UI_BASE_URL", mode="before")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Validate and normalize URL."""
        if not v or not v.startswith(("http://", "https://")):
            raise ValueError("Must be a valid HTTP/HTTPS URL")
        return v.rstrip("/")

    @field_validator(
        "HEADLESS",
        "VERIFY_SSL",
        "MOCK_API",
        "CI",
        "GITHUB_ACTIONS",
        "ALLURE_CLEAN",
        mode="before",
    )
    @classmethod
    def parse_bool(cls, v: str | bool) -> bool:
        """Parse boolean from string or bool."""
        if isinstance(v, bool):
            return v
        return v.lower() in ("true", "1", "yes", "on")

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def parse_log_level(cls, v: str) -> str:
        """Parse and validate log level."""
        if isinstance(v, str):
            return v.upper()
        return "INFO"

    @field_validator("PARALLEL_WORKERS", mode="before")
    @classmethod
    def parse_parallel_workers(cls, v: str | int) -> int:
        """Parse parallel workers, default to CPU count if 'auto'."""
        if isinstance(v, str) and v.lower() == "auto":
            return max(1, (os.cpu_count() or 4) - 1)
        return int(v)

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "Settings":
        """Cross-field validation."""
        # Warn if running in CI but not using headless
        if self.CI and not self.HEADLESS:
            warnings.warn(
                "Running in CI with HEADLESS=false may cause display issues",
                UserWarning,
                stacklevel=2,
            )

        # Warn if timeout is very high
        if self.TIMEOUT > 120:
            warnings.warn(
                f"TIMEOUT is set to {self.TIMEOUT}s which is very high",
                UserWarning,
                stacklevel=2,
            )

        # Warn if API timeout is very high
        if self.API_TIMEOUT > 60:
            warnings.warn(
                f"API_TIMEOUT is set to {self.API_TIMEOUT}s which is very high",
                UserWarning,
                stacklevel=2,
            )

        return self

    def get_all_settings(self) -> dict[str, Any]:
        """Return all configuration settings as a dictionary."""
        return self.model_dump()

    def get_settings_for_env(self, prefix: str = "") -> dict[str, Any]:
        """Get settings formatted for environment variable export."""
        settings = self.model_dump()
        if prefix:
            return {f"{prefix}_{k}": v for k, v in settings.items()}
        return settings

    def validate_settings(self) -> bool:
        """Validate that required settings are properly configured."""
        self.model_validate(self)
        return True

    def is_ci(self) -> bool:
        """Check if running in CI environment."""
        return self.CI or self.GITHUB_ACTIONS

    def should_mock_api(self) -> bool:
        """Check if API mocking should be enabled."""
        return self.MOCK_API or self.is_ci()

    def get_browser_launch_args(self) -> dict[str, Any]:
        """Get browser launch arguments for Playwright."""
        return {
            "headless": self.HEADLESS,
            "slow_mo": self.SLOW_MO,
        }

    def get_browser_context_args(self) -> dict[str, Any]:
        """Get browser context arguments for Playwright."""
        return {
            "base_url": self.UI_BASE_URL,
            "viewport": {"width": self.VIEWPORT_WIDTH, "height": self.VIEWPORT_HEIGHT},
        }


# Module-level settings cache
_settings: Settings | None = None


def get_settings() -> Settings:
    """Get the global settings instance (singleton)."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def get_setting(name: str, default: str | None = None) -> str | None:
    """Get a configuration value from environment.

    Args:
        name: The environment variable name.
        default: Default value if not set.

    Returns:
        The environment variable value or default.
    """
    return os.getenv(name, default)


def reload_settings() -> Settings:
    """Reload settings from environment (useful for testing)."""
    global _settings
    _settings = Settings()
    return _settings


# For backward compatibility, expose settings as module-level constants
_settings_instance = get_settings()
BASE_URL = _settings_instance.BASE_URL
UI_BASE_URL = _settings_instance.UI_BASE_URL
HEADLESS = _settings_instance.HEADLESS
BROWSER = _settings_instance.BROWSER
TIMEOUT = _settings_instance.TIMEOUT
RETRIES = _settings_instance.RETRIES
VIEWPORT_WIDTH = _settings_instance.VIEWPORT_WIDTH
VIEWPORT_HEIGHT = _settings_instance.VIEWPORT_HEIGHT
SLOW_MO = _settings_instance.SLOW_MO
API_TIMEOUT = _settings_instance.API_TIMEOUT
VERIFY_SSL = _settings_instance.VERIFY_SSL
MOCK_API = _settings_instance.MOCK_API
PARALLEL_WORKERS = _settings_instance.PARALLEL_WORKERS
LOG_LEVEL = _settings_instance.LOG_LEVEL
ALLURE_RESULTS_DIR = _settings_instance.ALLURE_RESULTS_DIR
ALLURE_CLEAN = _settings_instance.ALLURE_CLEAN
COVERAGE_THRESHOLD = _settings_instance.COVERAGE_THRESHOLD
CI = _settings_instance.CI
GITHUB_ACTIONS = _settings_instance.GITHUB_ACTIONS


def validate_settings() -> bool:
    """Validate that required settings are properly configured."""
    _settings_instance.validate_settings()
    return True


def get_non_default_settings() -> dict[str, Any]:
    """Get only settings that differ from their defaults.

    Useful for debugging and logging to see which settings have been customized.
    """
    settings = get_settings()
    defaults = Settings()
    result = {}
    for key in settings.model_fields:
        if getattr(settings, key) != getattr(defaults, key):
            result[key] = getattr(settings, key)
    return result


def export_settings_for_shell(prefix: str = "TEST") -> str:
    """Export settings as shell environment variable assignments.

    Args:
        prefix: Prefix for environment variable names.

    Returns:
        String with export statements suitable for sourcing in a shell.
    """
    settings = get_settings()
    lines = []
    for key, value in settings.model_dump().items():
        env_name = f"{prefix}_{key}"
        if isinstance(value, bool):
            lines.append(f'export {env_name}={str(value).lower()}')
        elif isinstance(value, str):
            lines.append(f'export {env_name}="{value}"')
        else:
            lines.append(f'export {env_name}={value}')
    return "\n".join(lines)
