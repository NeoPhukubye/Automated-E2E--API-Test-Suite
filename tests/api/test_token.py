"""Tests for token validation and auth token schema."""

import base64
import json

import allure
import pytest

from utils.assertions import assert_json_response, assert_status_code
from utils.schema_validator import validate_auth_token_schema


@pytest.mark.api
@allure.feature("Authentication")
class TestAuthToken:
    """Tests for auth token validation and schema."""

    @allure.severity(allure.severity_level.BLOCKER)
    @allure.story("Token Structure")
    def test_login_returns_token(self, api):
        """Verify login response contains a token field."""
        response = api.post(
            "/auth/login",
            json={"username": "mor_2314", "password": "83r5^_"},
        )
        assert_status_code(response, 201)
        data = assert_json_response(response)
        assert "token" in data
        assert isinstance(data["token"], str)
        assert len(data["token"]) > 0

    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story("Token Schema Validation")
    def test_login_response_schema_valid(self, api):
        """Verify login response matches the auth token schema."""
        response = api.post(
            "/auth/login",
            json={"username": "mor_2314", "password": "83r5^_"},
        )
        assert_status_code(response, 201)
        data = assert_json_response(response)
        validate_auth_token_schema(data)

    @allure.severity(allure.severity_level.NORMAL)
    @allure.story("Token Format")
    def test_token_is_non_empty_string(self, api):
        """Verify token is a non-empty string."""
        response = api.post(
            "/auth/login",
            json={"username": "mor_2314", "password": "83r5^_"},
        )
        assert_status_code(response, 201)
        data = assert_json_response(response)
        token = data.get("token", "")
        assert isinstance(token, str)
        assert token.strip() != ""

    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story("Token Claims")
    def test_token_identifies_the_user(self, api):
        """The JWT names the user who logged in. Its issue time varies, so tokens are not compared directly."""
        response = api.post(
            "/auth/login",
            json={"username": "mor_2314", "password": "83r5^_"},
        )
        assert_status_code(response, 201)
        payload = assert_json_response(response)["token"].split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        assert claims["user"] == "mor_2314"
        assert claims["sub"] == 2
