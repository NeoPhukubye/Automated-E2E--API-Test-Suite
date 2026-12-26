"""Tests for how the API reports errors."""

import allure
import pytest


@pytest.mark.api
@allure.feature("Error Handling")
class TestErrorResponses:
    """The API has no single error format, so each kind of error is pinned separately."""

    @allure.severity(allure.severity_level.NORMAL)
    @allure.story("Unknown Route")
    def test_unknown_route_returns_404(self, api):
        response = api.get("/no-such-route")
        assert response.status_code == 404
        assert "Cannot GET /no-such-route" in response.text

    @allure.severity(allure.severity_level.NORMAL)
    @allure.story("Validation Error Format")
    @pytest.mark.parametrize("resource", ["cart", "user"])
    def test_invalid_id_returns_a_json_error(self, api, resource):
        response = api.get(f"/{resource}s/abc")
        assert response.status_code == 400
        assert "application/json" in response.headers["content-type"]
        assert response.json() == {"status": "error", "message": f"{resource} id should be provided"}

    @allure.severity(allure.severity_level.NORMAL)
    @allure.story("Login Error Format")
    def test_login_error_is_plain_text(self, api):
        response = api.post("/auth/login", json={"username": "wrong", "password": "wrong"})
        assert response.status_code == 401
        assert "text/html" in response.headers["content-type"]

    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story("User Enumeration")
    def test_login_error_does_not_reveal_which_field_was_wrong(self, api):
        """Different messages would let an attacker find valid usernames."""
        unknown_user = api.post("/auth/login", json={"username": "nobody", "password": "wrong"})
        wrong_password = api.post("/auth/login", json={"username": "mor_2314", "password": "wrong"})
        assert unknown_user.status_code == wrong_password.status_code == 401
        assert unknown_user.text == wrong_password.text
