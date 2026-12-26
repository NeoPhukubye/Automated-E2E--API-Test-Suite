"""Offline stand-in for the FakeStore API.

It reproduces how the live API behaves, including its quirks, so that the same assertions
hold against both. The Live API workflow runs the suite without this mock to catch drift.
"""

import json
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import requests_mock as requests_mock_module

from config.settings import BASE_URL

JSON_TYPE = "application/json; charset=utf-8"
TEXT_TYPE = "text/html; charset=utf-8"
# The live API answers with an empty body, not `null`, for a missing product.
EMPTY = ""


def load_fixture(name: str) -> Any:
    """Load recorded live data from tests/fixtures/."""
    return json.loads((Path(__file__).parent / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))


class FakeStoreMock:
    """Answers requests from recorded data. Writes are echoed but, as on the live API, never stored."""

    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.collections: dict[str, list[dict[str, Any]]] = {
            name: load_fixture(name) for name in ("products", "carts", "users")
        }
        self.categories = load_fixture("categories")
        self.login = load_fixture("login")

    def register(self, mocker: requests_mock_module.Mocker) -> None:
        mocker.register_uri(requests_mock_module.ANY, requests_mock_module.ANY, text=self.respond)

    def respond(self, request: Any, context: Any) -> str:
        """Return the body for a request, and set the status and content type on the context."""
        # request.path and request.qs are lowercased by requests_mock, so parse the URL itself.
        url = urlparse(request.url)
        parts = [unquote(part) for part in url.path.strip("/").split("/")]
        query = {name: values[0] for name, values in parse_qs(url.query).items()}
        body = json.loads(request.text) if request.text else {}

        status, result = self._route(request.method, parts, query, body)
        context.status_code = status
        is_text = isinstance(result, str) and result != EMPTY
        context.headers["Content-Type"] = TEXT_TYPE if is_text else JSON_TYPE
        return result if isinstance(result, str) else json.dumps(result)

    def _route(self, method: str, parts: list[str], query: dict[str, str], body: dict[str, Any]) -> tuple[int, Any]:
        match method, parts:
            case "POST", ["auth", "login"]:
                return self._login(body)
            case "GET", ["products", "categories"]:
                return 200, self.categories
            case "GET", ["products", "category", category]:
                return 200, [p for p in self.collections["products"] if p["category"] == category]
            case "GET", ["carts", "user", user_id]:
                return 200, [c for c in self.collections["carts"] if str(c["userId"]) == user_id]
            case "GET", [name] if name in self.collections:
                return 200, self._list(name, query)
            case "POST", [name] if name in self.collections:
                new_id = {"id": len(self.collections[name]) + 1}
                return 201, new_id if name == "users" else {**new_id, **body}
            case _, [name, item_id] if name in self.collections:
                return self._item(method, name, item_id, body)
        return 404, f"<pre>Cannot {method} /{'/'.join(parts)}</pre>"

    def _login(self, body: dict[str, Any]) -> tuple[int, Any]:
        username, password = body.get("username"), body.get("password")
        if not username or not password:
            return 400, "username and password are not provided in JSON format"
        if any(u["username"] == username and u["password"] == password for u in self.collections["users"]):
            return 201, self.login
        return 401, "username or password is incorrect"

    def _list(self, name: str, query: dict[str, str]) -> list[dict[str, Any]]:
        items = self.collections[name]
        if name == "carts":
            start, end = query.get("startdate", ""), query.get("enddate", "9999")
            items = [c for c in items if start <= c["date"] <= end]
        # The live API limits before it sorts, and reads 0 as "no limit" and -1 as "all but the last".
        limit = int(query.get("limit", 0))
        items = items[:limit] if limit else items
        return items[::-1] if query.get("sort") == "desc" else items

    def _item(self, method: str, name: str, item_id: str, body: dict[str, Any]) -> tuple[int, Any]:
        numeric = item_id.lstrip("-").isdigit()
        if not numeric and name != "products":
            return 400, {"status": "error", "message": f"{name.removesuffix('s')} id should be provided"}
        if method in ("PUT", "PATCH"):
            # Only the submitted fields come back, not the merged resource. Users come back without an id.
            return 200, body if name == "users" else {"id": int(item_id), **body}
        found = next((item for item in self.collections[name] if str(item["id"]) == item_id), None)
        return 200, found or (EMPTY if name == "products" else None)
