"""Offline tests for the OpenAPI contract checker."""

import json
from typing import Any

import pytest
import requests

from portfolio.contract import Operation, operations, requires_body, sample, schema_errors

SPEC: dict[str, Any] = {
    "paths": {
        "/items/{item_id}": {
            "parameters": [{"name": "item_id", "in": "path", "required": True, "schema": {"type": "integer"}}],
            "get": {
                "parameters": [
                    {
                        "name": "currency",
                        "in": "query",
                        "required": True,
                        "schema": {"$ref": "#/components/schemas/Cur"},
                    },
                    {"name": "page", "in": "query", "schema": {"type": "integer"}},
                ],
                "responses": {
                    "200": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Item"}}}}
                },
            },
            "put": {"requestBody": {"required": True}, "responses": {}},
        }
    },
    "components": {
        "schemas": {
            "Cur": {"enum": ["ZAR", "USD"]},
            "Item": {
                "type": "object",
                "required": ["id", "tag"],
                "properties": {"id": {"type": "integer"}, "tag": {"$ref": "#/components/schemas/Tag"}},
            },
            "Tag": {"type": "string"},
        }
    },
}


def make_response(status: int, body: str) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = body.encode()
    return response


@pytest.fixture
def get_item() -> Operation:
    return next(operations(SPEC, "get"))


def test_fills_path_and_required_query_parameters(get_item: Operation) -> None:
    assert (get_item.path, get_item.params) == ("/items/1", {"currency": "ZAR"})


def test_requires_body(get_item: Operation) -> None:
    assert requires_body(next(operations(SPEC, "put")), SPEC)
    assert not requires_body(get_item, SPEC)


@pytest.mark.parametrize(
    ("schema", "expected"),
    [
        ({"type": "integer", "minimum": 5}, 5),
        ({"type": "integer", "exclusiveMinimum": 0}, 1),
        ({"type": "integer", "maximum": 0}, 0),
        ({"type": "integer", "default": 0}, 0),
        ({"anyOf": [{"type": "boolean"}, {"type": "null"}]}, False),
        ({"type": "array", "items": {"type": "integer"}}, [1]),
        ({"type": "string", "minLength": 8}, "samplexx"),
        ({"type": "string", "maxLength": 3}, "sam"),
        ({"type": "string", "format": "date"}, "2026-01-15"),
        ({}, "sample"),
    ],
)
def test_sample(schema: dict[str, Any], expected: Any) -> None:
    assert sample(schema, SPEC) == expected


def test_matching_response_has_no_errors(get_item: Operation) -> None:
    assert schema_errors(get_item, make_response(200, json.dumps({"id": 1, "tag": "new"})), SPEC) == []


def test_reports_violations_behind_nested_references(get_item: Operation) -> None:
    errors = schema_errors(get_item, make_response(200, json.dumps({"id": "1", "tag": 2})), SPEC)
    assert sorted(e.split(":")[0] for e in errors) == ["$.id", "$.tag"]


def test_reports_body_that_is_not_json(get_item: Operation) -> None:
    assert schema_errors(get_item, make_response(200, "<html>"), SPEC)


def test_ignores_error_bodies(get_item: Operation) -> None:
    assert schema_errors(get_item, make_response(404, "{}"), SPEC) == []
