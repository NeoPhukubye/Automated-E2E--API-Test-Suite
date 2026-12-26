"""JSON Schema validation contracts for API responses using Pydantic models."""

from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

T = TypeVar("T", bound=BaseModel)


class Rating(BaseModel):
    """Product rating model."""

    rate: float = Field(ge=0, le=5)
    count: int = Field(ge=0)


class Product(BaseModel):
    """Product response model matching FakeStore API."""

    id: int
    title: str = Field(min_length=1)
    price: float = Field(ge=0)
    description: str
    category: str = Field(min_length=1)
    image: str = Field(pattern=r"^https?://")
    rating: Rating | None = None

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
    )


class CartProduct(BaseModel):
    """Product within a cart."""

    product_id: int
    quantity: int = Field(ge=1)

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )


class Cart(BaseModel):
    """Cart response model."""

    id: int
    user_id: int
    date: str
    products: list[CartProduct]
    v: int | None = Field(default=None, alias="__v")

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
    )


class Geolocation(BaseModel):
    """Geolocation coordinates."""

    lat: str
    long: str


class Address(BaseModel):
    """User address model."""

    city: str
    street: str
    number: int | float
    zipcode: str
    geolocation: Geolocation


class Name(BaseModel):
    """User name model."""

    firstname: str = Field(min_length=1)
    lastname: str = Field(min_length=1)

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )


class User(BaseModel):
    """User response model."""

    id: int
    email: str
    username: str = Field(min_length=1)
    password: str
    name: Name
    address: Address
    phone: str
    v: int | None = Field(default=None, alias="__v")

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
    )


class AuthToken(BaseModel):
    """Auth token response model."""

    token: str = Field(min_length=1)


# Schema dictionaries for backward compatibility with jsonschema
PRODUCT_SCHEMA = {
    "type": "object",
    "required": ["id", "title", "price", "description", "category", "image"],
    "properties": {
        "id": {"type": "number"},
        "title": {"type": "string", "minLength": 1},
        "price": {"type": "number", "minimum": 0},
        "description": {"type": "string"},
        "category": {"type": "string", "minLength": 1},
        "image": {"type": "string", "format": "uri"},
        "rating": {
            "type": "object",
            "properties": {
                "rate": {"type": "number", "minimum": 0, "maximum": 5},
                "count": {"type": "integer", "minimum": 0},
            },
        },
    },
    "additionalProperties": False,
}

CART_SCHEMA = {
    "type": "object",
    "required": ["id", "userId", "date", "products"],
    "properties": {
        "id": {"type": "number"},
        "userId": {"type": "number"},
        "date": {"type": "string"},
        "products": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["productId", "quantity"],
                "properties": {
                    "productId": {"type": "number"},
                    "quantity": {"type": "number", "minimum": 1},
                },
            },
        },
        "__v": {"type": "number"},
    },
    "additionalProperties": False,
}

USER_SCHEMA = {
    "type": "object",
    "required": ["id", "email", "username", "password", "name", "address", "phone"],
    "properties": {
        "id": {"type": "number"},
        "email": {"type": "string"},
        "username": {"type": "string", "minLength": 1},
        "password": {"type": "string"},
        "name": {
            "type": "object",
            "required": ["firstname", "lastname"],
            "properties": {
                "firstname": {"type": "string", "minLength": 1},
                "lastname": {"type": "string", "minLength": 1},
            },
        },
        "address": {
            "type": "object",
            "required": ["city", "street", "number", "zipcode", "geolocation"],
            "properties": {
                "city": {"type": "string"},
                "street": {"type": "string"},
                "number": {"type": ["integer", "number"]},
                "zipcode": {"type": "string"},
                "geolocation": {
                    "type": "object",
                    "required": ["lat", "long"],
                    "properties": {
                        "lat": {"type": "string"},
                        "long": {"type": "string"},
                    },
                },
            },
        },
        "phone": {"type": "string"},
        "__v": {"type": "number"},
    },
    "additionalProperties": False,
}

AUTH_TOKEN_SCHEMA = {
    "type": "object",
    "required": ["token"],
    "properties": {
        "token": {"type": "string", "minLength": 1},
    },
}

LOGIN_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["id", "username", "email", "firstName", "lastName"],
    "properties": {
        "id": {"type": "number"},
        "username": {"type": "string", "minLength": 1},
        "email": {"type": "string", "format": "email"},
        "firstName": {"type": "string", "minLength": 1},
        "lastName": {"type": "string", "minLength": 1},
        "gender": {"type": "string"},
        "image": {"type": "string", "format": "uri"},
        "token": {"type": "string", "minLength": 1},
    },
    "additionalProperties": False,
}


def validate_product_schema(product: dict[str, Any]) -> Product:
    """Validate a product response against the Pydantic model.

    Args:
        product: Product dictionary to validate.

    Returns:
        Validated Product model instance.

    Raises:
        ValidationError: If validation fails.
    """
    return Product.model_validate(product)


def validate_cart_schema(cart: dict[str, Any]) -> Cart:
    """Validate a cart response against the Pydantic model."""
    return Cart.model_validate(cart)


def validate_user_schema(user: dict[str, Any]) -> User:
    """Validate a user response against the Pydantic model."""
    return User.model_validate(user)


def validate_auth_token_schema(response: dict[str, Any]) -> AuthToken:
    """Validate an auth token response against the Pydantic model."""
    return AuthToken.model_validate(response)


def validate_products(products: list[dict[str, Any]]) -> list[Product]:
    """Validate a list of product responses against the schema."""
    if not isinstance(products, list):
        raise TypeError(f"Expected list, got {type(products).__name__}")
    return [validate_product_schema(p) for p in products]
