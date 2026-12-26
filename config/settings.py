"""Test suite settings, read from environment variables and .env."""

from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated settings. A bad value stops the run with a message that names the variable."""

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, env_ignore_empty=True, extra="ignore")

    BASE_URL: str = Field(default="https://fakestoreapi.com", description="Base URL for API tests")
    UI_BASE_URL: str = Field(default="https://www.saucedemo.com", description="Base URL for E2E tests")

    HEADLESS: bool = Field(default=True, description="Run the browser without a window")
    BROWSER: Literal["chromium", "firefox", "webkit"] = Field(
        default="chromium", description="Browser for E2E tests; the --browser option overrides it"
    )
    TIMEOUT: int = Field(default=30, ge=1, le=300, description="E2E timeout in seconds")
    VIEWPORT_WIDTH: int = Field(default=1280, ge=320, le=3840)
    VIEWPORT_HEIGHT: int = Field(default=720, ge=240, le=2160)
    SLOW_MO: int = Field(default=0, ge=0, le=5000, description="Delay between browser actions in ms, for debugging")

    API_TIMEOUT: int = Field(default=30, ge=1, le=120, description="API request timeout in seconds")
    RETRIES: int = Field(default=3, ge=0, le=10, description="Retries for API requests that are safe to repeat")
    VERIFY_SSL: bool = Field(default=True, description="Verify SSL certificates for API requests")
    MOCK_API: bool | None = Field(default=None, description="Use the mock API; when unset, only CI does")
    CI: bool = Field(default=False, description="Set by GitHub Actions and most other CI services")

    @field_validator("BASE_URL", "UI_BASE_URL")
    @classmethod
    def _normalize_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return value.rstrip("/")

    @property
    def use_mock_api(self) -> bool:
        """MOCK_API decides when set. Otherwise CI uses the mock, because Cloudflare may block its runners."""
        return self.CI if self.MOCK_API is None else self.MOCK_API


settings = Settings()

BASE_URL = settings.BASE_URL
UI_BASE_URL = settings.UI_BASE_URL
HEADLESS = settings.HEADLESS
BROWSER = settings.BROWSER
TIMEOUT = settings.TIMEOUT
VIEWPORT_WIDTH = settings.VIEWPORT_WIDTH
VIEWPORT_HEIGHT = settings.VIEWPORT_HEIGHT
SLOW_MO = settings.SLOW_MO
API_TIMEOUT = settings.API_TIMEOUT
RETRIES = settings.RETRIES
VERIFY_SSL = settings.VERIFY_SSL
