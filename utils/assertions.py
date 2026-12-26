"""Common assertion helpers for tests."""

from typing import Any

import allure
from requests.models import Response


def assert_status_code(
    response: Response,
    expected: int,
    message: str = "",
    accepted_codes: list[int] | None = None,
) -> None:
    """Assert response status code with detailed failure message."""
    actual = response.status_code
    valid_codes = [expected] + (accepted_codes or [])
    msg = message or f"Expected status {valid_codes}, got {actual}"
    if actual not in valid_codes:
        try:
            body = response.json()
        except Exception:
            body = response.text
        allure.attach(str(body), name="Response Body", attachment_type=allure.attachment_type.JSON)
        allure.attach(
            str(actual),
            name="Actual Status",
            attachment_type=allure.attachment_type.TEXT,
        )
    assert actual in valid_codes, msg


def assert_json_response(response: Response, message: str = "") -> Any:
    """Assert response is valid JSON and return parsed data."""
    try:
        data = response.json()
    except Exception as e:
        allure.attach(
            response.text,
            name="Response Text",
            attachment_type=allure.attachment_type.TEXT,
        )
        raise AssertionError(message or f"Response is not valid JSON: {e}") from e
    return data


def assert_list_not_empty(items: list[Any], message: str = "") -> None:
    """Assert a list is not empty."""
    msg = message or "Expected non-empty list"
    assert isinstance(items, list), f"{msg}: got {type(items).__name__}"
    assert len(items) > 0, msg


def assert_has_keys(data: dict[str, Any], required_keys: list[str], message: str = ""):
    """Assert a dictionary has all required keys."""
    missing = [k for k in required_keys if k not in data]
    msg = message or f"Missing required keys: {missing}"
    assert not missing, msg
