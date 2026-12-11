"""Common assertion helpers for tests."""

import re
from collections.abc import Sequence
from typing import Any

import allure
from jsonschema import ValidationError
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


def assert_schema_valid(
    data: dict[str, Any],
    schema: dict[str, Any],
    entity_name: str = "entity",
    index: int | None = None,
) -> None:
    """Validate data against JSON schema with detailed error reporting."""
    from jsonschema import validate

    try:
        validate(instance=data, schema=schema)
    except ValidationError as e:
        idx_msg = f" at index {index}" if index is not None else ""
        msg = f"{entity_name}{idx_msg} validation failed: {e.message}"
        allure.attach(
            str(data),
            name=f"{entity_name} Data",
            attachment_type=allure.attachment_type.JSON,
        )
        allure.attach(str(e), name="Validation Error", attachment_type=allure.attachment_type.TEXT)
        raise AssertionError(msg) from e


def assert_list_not_empty(items: list[Any], message: str = "") -> None:
    """Assert a list is not empty."""
    msg = message or "Expected non-empty list"
    assert isinstance(items, list), f"{msg}: got {type(items).__name__}"
    assert len(items) > 0, msg


def assert_list_length(items: Sequence[Any], expected: int, message: str = "") -> None:
    """Assert a list has an exact length."""
    msg = message or f"Expected list length {expected}, got {len(items)}"
    assert len(items) == expected, msg


def assert_list_unique(items: Sequence[Any], message: str = "") -> None:
    """Assert all items in a list are unique."""
    msg = message or f"Expected unique items, found duplicates: {[x for x in items if items.count(x) > 1]}"
    assert len(items) == len(set(items)), msg


def assert_has_keys(data: dict[str, Any], required_keys: list[str], message: str = ""):
    """Assert a dictionary has all required keys."""
    missing = [k for k in required_keys if k not in data]
    msg = message or f"Missing required keys: {missing}"
    assert not missing, msg


def assert_has_no_keys(data: dict[str, Any], forbidden_keys: list[str], message: str = ""):
    """Assert a dictionary does not contain any forbidden keys."""
    present = [k for k in forbidden_keys if k in data]
    msg = message or f"Forbidden keys present: {present}"
    assert not present, msg


def assert_field_type(data: dict[str, Any], field: str, expected_type: type, message: str = ""):
    """Assert a field exists and is of expected type."""
    assert field in data, f"Field '{field}' not in data"
    actual = data[field]
    msg = message or f"Field '{field}' expected {expected_type.__name__}, got {type(actual).__name__}"
    assert isinstance(actual, expected_type), msg


def assert_field_value(data: dict[str, Any], field: str, expected: Any, message: str = ""):
    """Assert a field has a specific value."""
    assert field in data, f"Field '{field}' not in data"
    actual = data[field]
    msg = message or f"Field '{field}' expected {expected!r}, got {actual!r}"
    assert actual == expected, msg


def assert_field_not_empty(data: dict[str, Any], field: str, message: str = ""):
    """Assert a field exists and is not empty/None."""
    assert field in data, f"Field '{field}' not in data"
    actual = data[field]
    msg = message or f"Field '{field}' should not be empty, got {actual!r}"
    assert actual is not None and actual != "", msg


def assert_field_in_range(
    data: dict[str, Any],
    field: str,
    min_val: float | None = None,
    max_val: float | None = None,
    message: str = "",
):
    """Assert a numeric field is within a range."""
    assert field in data, f"Field '{field}' not in data"
    value = data[field]
    if min_val is not None:
        msg = message or f"Field '{field}' value {value} < minimum {min_val}"
        assert value >= min_val, msg
    if max_val is not None:
        msg = message or f"Field '{field}' value {value} > maximum {max_val}"
        assert value <= max_val, msg


def assert_response_time(response, max_seconds: float, message: str = ""):
    """Assert response time is within acceptable limit."""
    elapsed = response.elapsed.total_seconds()
    msg = message or f"Response time {elapsed:.3f}s exceeds limit {max_seconds}s"
    assert elapsed <= max_seconds, msg


def assert_response_time_range(response, min_seconds: float, max_seconds: float, message: str = ""):
    """Assert response time is within a range."""
    elapsed = response.elapsed.total_seconds()
    msg = message or f"Response time {elapsed:.3f}s outside range [{min_seconds}, {max_seconds}]"
    assert min_seconds <= elapsed <= max_seconds, msg


def assert_content_type(response, expected: str = "application/json", message: str = ""):
    """Assert response Content-Type header."""
    actual = response.headers.get("Content-Type", "")
    msg = message or f"Expected Content-Type '{expected}', got '{actual}'"
    assert expected in actual, msg


def assert_headers_present(response, headers: list[str], message: str = ""):
    """Assert response has all required headers."""
    missing = [h for h in headers if h not in response.headers]
    msg = message or f"Missing headers: {missing}"
    assert not missing, msg


def assert_header_value(response, header: str, expected: str, message: str = ""):
    """Assert a response header has the expected value."""
    actual = response.headers.get(header, "")
    msg = message or f"Header '{header}' expected '{expected}', got '{actual}'"
    assert actual == expected, msg


def assert_field_exists(data: dict[str, Any], field: str, message: str = ""):
    """Assert a field exists in the data."""
    msg = message or f"Field '{field}' not found in data"
    assert field in data, msg


def assert_field_not_exists(data: dict[str, Any], field: str, message: str = ""):
    """Assert a field does not exist in the data."""
    msg = message or f"Field '{field}' should not exist in data"
    assert field not in data, msg


def assert_list_contains(items: list[Any], expected_item: Any, message: str = ""):
    """Assert a list contains a specific item."""
    msg = message or f"Expected list to contain {expected_item!r}"
    assert expected_item in items, msg


def assert_list_not_contains(items: list[Any], unexpected_item: Any, message: str = ""):
    """Assert a list does not contain a specific item."""
    msg = message or f"Expected list to not contain {unexpected_item!r}"
    assert unexpected_item not in items, msg


def assert_list_contains_all(items: list[Any], expected_items: list[Any], message: str = ""):
    """Assert a list contains all expected items."""
    missing = [item for item in expected_items if item not in items]
    msg = message or f"Expected list to contain all of {expected_items}, missing: {missing}"
    assert not missing, msg


def assert_list_is_sorted(
    items: Sequence[Any],
    key: Any | None = None,
    reverse: bool = False,
    message: str = "",
):
    """Assert a list is sorted."""
    sorted_items = sorted(items, key=key, reverse=reverse)
    msg = message or f"Expected list to be sorted (reverse={reverse}): {items} != {sorted_items}"
    assert items == sorted_items, msg


def assert_dict_equal(
    actual: dict[str, Any],
    expected: dict[str, Any],
    message: str = "",
    ignore_keys: list[str] | None = None,
) -> None:
    """Assert two dictionaries are equal, optionally ignoring keys."""
    ignore_keys = ignore_keys or []
    filtered_actual = {k: v for k, v in actual.items() if k not in ignore_keys}
    filtered_expected = {k: v for k, v in expected.items() if k not in ignore_keys}
    msg = message or f"Dicts not equal: {filtered_actual} != {filtered_expected}"
    assert filtered_actual == filtered_expected, msg


def assert_dict_subset(subset: dict[str, Any], superset: dict[str, Any], message: str = ""):
    """Assert all key-value pairs in subset exist in superset."""
    missing = {}
    for k, v in subset.items():
        if k not in superset:
            missing[k] = v
        elif superset[k] != v:
            missing[k] = f"expected {v!r}, got {superset[k]!r}"
    msg = message or f"Subset not found in superset: {missing}"
    assert not missing, msg


def assert_dict_keys_match(data: dict[str, Any], expected_keys: set[str], message: str = ""):
    """Assert dictionary keys exactly match expected set."""
    actual_keys = set(data.keys())
    msg = message or f"Keys mismatch: expected {expected_keys}, got {actual_keys}"
    assert actual_keys == expected_keys, msg


def assert_numeric_range(
    value: int | float,
    min_val: float | None = None,
    max_val: float | None = None,
    message: str = "",
) -> None:
    """Assert a numeric value is within a range."""
    if min_val is not None:
        msg = message or f"Value {value} is less than minimum {min_val}"
        assert value >= min_val, msg
    if max_val is not None:
        msg = message or f"Value {value} is greater than maximum {max_val}"
        assert value <= max_val, msg


def assert_string_matches(value: str, pattern: str, message: str = ""):
    """Assert a string matches a regex pattern."""
    msg = message or f"String '{value}' does not match pattern '{pattern}'"
    assert re.match(pattern, value), msg


def assert_string_not_matches(value: str, pattern: str, message: str = ""):
    """Assert a string does not match a regex pattern."""
    msg = message or f"String '{value}' unexpectedly matches pattern '{pattern}'"
    assert not re.match(pattern, value), msg


def assert_string_length(value: str, min_len: int = 0, max_len: int | None = None, message: str = "") -> None:
    """Assert a string length is within bounds."""
    if min_len:
        msg = message or f"String length {len(value)} is less than minimum {min_len}"
        assert len(value) >= min_len, msg
    if max_len is not None:
        msg = message or f"String length {len(value)} exceeds maximum {max_len}"
        assert len(value) <= max_len, msg


def assert_string_contains(value: str, substring: str, message: str = ""):
    """Assert a string contains a substring."""
    msg = message or f"String '{value}' does not contain '{substring}'"
    assert substring in value, msg


def assert_string_not_contains(value: str, substring: str, message: str = ""):
    """Assert a string does not contain a substring."""
    msg = message or f"String '{value}' unexpectedly contains '{substring}'"
    assert substring not in value, msg


def assert_is_true(value: Any, message: str = ""):
    """Assert a value is truthy."""
    msg = message or f"Expected truthy value, got {value!r}"
    assert value, msg


def assert_is_false(value: Any, message: str = ""):
    """Assert a value is falsy."""
    msg = message or f"Expected falsy value, got {value!r}"
    assert not value, msg


def assert_is_none(value: Any, message: str = ""):
    """Assert a value is None."""
    msg = message or f"Expected None, got {value!r}"
    assert value is None, msg


def assert_is_not_none(value: Any, message: str = ""):
    """Assert a value is not None."""
    msg = message or f"Expected not None, got {value!r}"
    assert value is not None, msg


def assert_instance_of(obj: Any, expected_type: type, message: str = ""):
    """Assert an object is an instance of the expected type."""
    msg = message or f"Expected {expected_type.__name__}, got {type(obj).__name__}"
    assert isinstance(obj, expected_type), msg


def assert_greater_than(actual: int | float, expected: int | float, message: str = ""):
    """Assert actual is greater than expected."""
    msg = message or f"Expected {actual} > {expected}"
    assert actual > expected, msg


def assert_less_than(actual: int | float, expected: int | float, message: str = ""):
    """Assert actual is less than expected."""
    msg = message or f"Expected {actual} < {expected}"
    assert actual < expected, msg


def assert_greater_equal(actual: int | float, expected: int | float, message: str = ""):
    """Assert actual is greater than or equal to expected."""
    msg = message or f"Expected {actual} >= {expected}"
    assert actual >= expected, msg


def assert_less_equal(actual: int | float, expected: int | float, message: str = ""):
    """Assert actual is less than or equal to expected."""
    msg = message or f"Expected {actual} <= {expected}"
    assert actual <= expected, msg


def assert_almost_equal(actual: float, expected: float, places: int = 7, message: str = ""):
    """Assert two floats are almost equal within given decimal places."""
    msg = message or f"Expected {actual} ≈ {expected} (places={places})"
    assert round(abs(actual - expected), places) == 0, msg


def assert_url_contains(response, fragment: str, message: str = ""):
    """Assert the response URL contains a fragment."""
    actual = response.url
    msg = message or f"Expected URL to contain '{fragment}', got '{actual}'"
    assert fragment in actual, msg


def assert_not_empty(value: Any, message: str = ""):
    """Assert a value is not empty (not None, not empty string/list/dict)."""
    msg = message or f"Expected non-empty value, got {value!r}"
    assert value is not None and value != "" and value != [] and value != {}, msg


def assert_empty(value: Any, message: str = ""):
    """Assert a value is empty (None, empty string/list/dict)."""
    msg = message or f"Expected empty value, got {value!r}"
    assert value is None or value == "" or value == [] or value == {}, msg


def assert_is_uuid(value: str, version: int = 4, message: str = "") -> None:
    """Assert a string is a valid UUID."""
    import uuid

    msg = message or f"Expected valid UUID, got {value!r}"
    try:
        uuid_obj = uuid.UUID(value, version=version)
        assert str(uuid_obj) == value, msg
    except (ValueError, AttributeError):
        raise AssertionError(msg) from None


def assert_is_iso_timestamp(value: str, message: str = "") -> None:
    """Assert a string is a valid ISO 8601 timestamp."""
    from datetime import datetime

    msg = message or f"Expected valid ISO timestamp, got {value!r}"
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        raise AssertionError(msg) from None


def assert_is_iso_date(value: str, message: str = "") -> None:
    """Assert a string is a valid ISO 8601 date."""
    from datetime import date

    msg = message or f"Expected valid ISO date, got {value!r}"
    try:
        date.fromisoformat(value)
    except (ValueError, AttributeError):
        raise AssertionError(msg) from None


def assert_is_valid_email(value: str, message: str = "") -> None:
    """Assert a string is a valid email address."""
    import re

    msg = message or f"Expected valid email, got {value!r}"
    email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    assert re.match(email_pattern, value), msg


def assert_is_valid_phone(value: str, message: str = "") -> None:
    """Assert a string is a valid phone number (E.164 format)."""
    import re

    msg = message or f"Expected valid phone number, got {value!r}"
    phone_pattern = r"^\+\d{10,15}$"
    assert re.match(phone_pattern, value), msg
