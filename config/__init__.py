"""Configuration package for the test suite."""

from config.settings import (
    API_TIMEOUT,
    BASE_URL,
    BROWSER,
    HEADLESS,
    MOCK_API,
    RETRIES,
    SLOW_MO,
    TIMEOUT,
    UI_BASE_URL,
    VERIFY_SSL,
    VIEWPORT_HEIGHT,
    VIEWPORT_WIDTH,
    get_setting,
    get_settings,
    validate_settings,
)

__all__ = [
    "BASE_URL",
    "UI_BASE_URL",
    "HEADLESS",
    "BROWSER",
    "TIMEOUT",
    "RETRIES",
    "VIEWPORT_WIDTH",
    "VIEWPORT_HEIGHT",
    "SLOW_MO",
    "API_TIMEOUT",
    "VERIFY_SSL",
    "MOCK_API",
    "get_setting",
    "get_settings",
    "validate_settings",
]
