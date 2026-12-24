"""Derive requests from an OpenAPI document and check the responses against it."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import requests
from jsonschema import Draft202012Validator

Spec = dict[str, Any]
BODY_METHODS = ("post", "put", "patch")


@dataclass(frozen=True)
class Operation:
    method: str
    path: str
    definition: Spec
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.method.upper()} {self.path}"


def resolve(schema: Spec, spec: Spec) -> Spec:
    """Follow local $ref pointers until a concrete schema is reached."""
    while "$ref" in schema:
        node: Any = spec
        for part in schema["$ref"].removeprefix("#/").split("/"):
            node = node[part.replace("~1", "/").replace("~0", "~")]
        schema = node
    return schema


def sample(schema: Spec, spec: Spec) -> Any:
    """Return a simple value that satisfies a parameter schema."""
    schema = resolve(schema, spec)
    for key in ("example", "default"):
        if schema.get(key) is not None:
            return schema[key]
    for key in ("examples", "enum"):
        if schema.get(key):
            return schema[key][0]
    for key in ("anyOf", "oneOf", "allOf"):
        if schema.get(key):
            return sample(schema[key][0], spec)
    kind = schema.get("type")
    if kind in ("integer", "number"):
        if "exclusiveMinimum" in schema:
            return schema["exclusiveMinimum"] + 1
        return schema.get("minimum", min(1, schema.get("maximum", 1)))
    if kind == "boolean":
        return False
    if kind == "array":
        return [sample(schema.get("items", {}), spec)]
    formats = {
        "date": "2026-01-15",
        "date-time": "2026-01-15T12:00:00Z",
        "uuid": "00000000-0000-4000-8000-000000000000",
        "email": "qa@example.com",
    }
    text = "sample".ljust(schema.get("minLength", 0), "x")[: schema.get("maxLength")]
    return formats.get(schema.get("format", ""), text)


def operations(spec: Spec, *methods: str) -> Iterator[Operation]:
    """Yield operations with path parameters filled in and required query parameters sampled."""
    for path, item in spec.get("paths", {}).items():
        for method in methods:
            if method not in item:
                continue
            url, query = path, {}
            for raw in [*item.get("parameters", []), *item[method].get("parameters", [])]:
                param = resolve(raw, spec)
                value = sample(param.get("schema", {}), spec)
                if param["in"] == "path":
                    url = url.replace(f"{{{param['name']}}}", quote(str(value), safe=""))
                elif param["in"] == "query" and param.get("required"):
                    query[param["name"]] = value
            yield Operation(method, url, item[method], query)


def requires_body(operation: Operation, spec: Spec) -> bool:
    return bool(resolve(operation.definition.get("requestBody", {}), spec).get("required"))


def schema_errors(operation: Operation, response: requests.Response, spec: Spec) -> list[str]:
    """Validate a successful JSON response against its documented schema.

    Error bodies are left out: FastAPI documents its own 422 shape for every route,
    even when the application deliberately returns another.
    """
    if not response.ok:
        return []
    documented = operation.definition.get("responses", {}).get(str(response.status_code))
    if not documented:
        return []
    schema = resolve(documented, spec).get("content", {}).get("application/json", {}).get("schema")
    if not schema:
        return []
    try:
        body = response.json()
    except ValueError:
        return ["documented as JSON but the body is not JSON"]
    # Embedding components keeps "#/components/..." references resolvable.
    validator = Draft202012Validator({**schema, "components": spec.get("components", {})})
    return [f"{error.json_path}: {error.message[:160]}" for error in validator.iter_errors(body)]
