"""Randomized test data generation using Faker."""

import string
from dataclasses import dataclass, field
from typing import Any

from faker import Faker


@dataclass
class UserData:
    """Structured user test data."""

    email: str
    username: str
    password: str
    firstname: str
    lastname: str
    city: str
    street: str
    number: int
    zipcode: str
    lat: str
    long: str
    phone: str

    def to_dict(self) -> dict[str, Any]:
        """Convert to API payload format."""
        return {
            "email": self.email,
            "username": self.username,
            "password": self.password,
            "name": {
                "firstname": self.firstname,
                "lastname": self.lastname,
            },
            "address": {
                "city": self.city,
                "street": self.street,
                "number": self.number,
                "zipcode": self.zipcode,
                "geolocation": {
                    "lat": self.lat,
                    "long": self.long,
                },
            },
            "phone": self.phone,
        }


@dataclass
class ProductData:
    """Structured product test data."""

    title: str
    price: float
    description: str
    image: str
    category: str

    def to_dict(self) -> dict[str, Any]:
        """Convert to API payload format."""
        return {
            "title": self.title,
            "price": self.price,
            "description": self.description,
            "image": self.image,
            "category": self.category,
        }


@dataclass
class CartData:
    """Structured cart test data."""

    user_id: int
    date: str
    products: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to API payload format."""
        return {
            "userId": self.user_id,
            "date": self.date,
            "products": self.products,
        }


class DataGenerator:
    """Generates randomized test data using Faker for test isolation."""

    VALID_CATEGORIES = [
        "electronics",
        "jewelery",
        "men's clothing",
        "women's clothing",
    ]

    def __init__(self, locale: str = "en_US", seed: int | None = 42):
        self._fake = Faker(locale)
        # Seed for reproducibility in CI
        if seed is not None:
            self._fake.seed_instance(seed)

    def reset_seed(self, seed: int) -> None:
        """Reset the Faker seed for reproducible data."""
        self._fake.seed_instance(seed)

    def first_name(self) -> str:
        return self._fake.first_name()

    def last_name(self) -> str:
        return self._fake.last_name()

    def full_name(self) -> str:
        return self._fake.name()

    def email(self) -> str:
        return self._fake.email()

    def username(self) -> str:
        return self._fake.user_name()

    def password(self, length: int = 12) -> str:
        return self._fake.password(length=length)

    def postal_code(self) -> str:
        return self._fake.postcode()

    def address(self) -> str:
        return self._fake.address()

    def phone_number(self) -> str:
        return self._fake.phone_number()

    def city(self) -> str:
        return self._fake.city()

    def state(self) -> str:
        return self._fake.state()

    def country(self) -> str:
        return self._fake.country()

    def street_number(self) -> str:
        return self._fake.building_number()

    def street_name(self) -> str:
        return self._fake.street_name()

    def url(self) -> str:
        return self._fake.url()

    def random_int(self, min: int = 0, max: int = 100) -> int:
        return self._fake.random_int(min=min, max=max)

    def random_float(self, min: float = 0.0, max: float = 1000.0, precision: int = 2) -> float:
        return float(round(self._fake.random.uniform(min, max), precision))

    def random_choice(self, choices: list[Any]) -> Any:
        return self._fake.random.choice(choices)

    def random_sample(self, population: list[Any], k: int = 1) -> list[Any]:
        return list(self._fake.random.sample(population, k=k))

    def random_bool(self) -> bool:
        return bool(self._fake.random.random() > 0.5)

    def sentence(self, nb_words: int = 10) -> str:
        return self._fake.sentence(nb_words=nb_words)

    def paragraph(self, nb_sentences: int = 3) -> str:
        return self._fake.paragraph(nb_sentences=nb_sentences)

    def date_between(self, start_date: str = "-30d", end_date: str = "today") -> str:
        """Generate a date string between start and end."""
        return self._fake.date_between(start_date=start_date, end_date=end_date).isoformat()

    def date_time_between(self, start_date: str = "-30d", end_date: str = "now") -> str:
        """Generate a datetime string between start and end."""
        return self._fake.date_time_between(start_date=start_date, end_date=end_date).isoformat()

    def generate_user_data(self) -> UserData:
        """Generate structured user test data."""
        return UserData(
            email=self.email(),
            username=self.username(),
            password=self.password(),
            firstname=self.first_name(),
            lastname=self.last_name(),
            city=self.city(),
            street=f"{self.street_number()} {self.street_name()}",
            number=self.random_int(1, 999),
            zipcode=self.postal_code(),
            lat=str(self._fake.latitude()),
            long=str(self._fake.longitude()),
            phone=self.phone_number(),
        )

    def generate_product_data(self) -> ProductData:
        """Generate structured product test data."""
        return ProductData(
            title=self._fake.sentence(nb_words=3),
            price=self.random_float(1.0, 1000.0),
            description=self._fake.sentence(nb_words=10),
            image=f"https://i.pravatar.cc/150?img={self.random_int(1, 70)}",
            category=self.random_choice(self.VALID_CATEGORIES),
        )

    def generate_cart_data(
        self,
        user_id: int = 1,
        product_ids: list[int] | None = None,
        quantities: list[int] | None = None,
    ) -> CartData:
        """Generate structured cart test data."""
        if product_ids is None:
            product_ids = [self.random_int(1, 20) for _ in range(self.random_int(1, 3))]
        if quantities is None:
            quantities = [self.random_int(1, 5) for _ in product_ids]

        return CartData(
            user_id=user_id,
            date=self.date_between(),
            products=[{"productId": pid, "quantity": qty} for pid, qty in zip(product_ids, quantities, strict=False)],
        )

    def generate_user_payload(self) -> dict[str, Any]:
        """Generate a complete user payload matching the API schema."""
        return self.generate_user_data().to_dict()

    def generate_product_payload(self) -> dict[str, Any]:
        """Generate a product payload for API tests."""
        return self.generate_product_data().to_dict()

    def generate_cart_payload(
        self,
        user_id: int = 1,
        product_ids: list[int] | None = None,
        quantities: list[int] | None = None,
    ) -> dict[str, Any]:
        """Generate a cart payload for API tests."""
        return self.generate_cart_data(user_id, product_ids, quantities).to_dict()

    def generate_login_credentials(self) -> dict[str, str]:
        """Generate valid login credentials for the FakeStore API."""
        return {
            "username": "mor_2314",
            "password": "83r5^_",
        }

    def generate_invalid_login_credentials(self) -> dict[str, str]:
        """Generate invalid login credentials for negative testing."""
        return {
            "username": self.username(),
            "password": self.password(),
        }

    def generate_boundary_test_data(self) -> dict[str, dict[str, Any]]:
        """Generate boundary value test data for edge case testing."""
        return {
            "min_price_product": {
                "title": "Min Price Product",
                "price": 0.01,
                "description": "Product with minimum price",
                "image": "https://example.com/min.jpg",
                "category": "electronics",
            },
            "max_price_product": {
                "title": "Max Price Product",
                "price": 999999.99,
                "description": "Product with maximum price",
                "image": "https://example.com/max.jpg",
                "category": "electronics",
            },
            "empty_title_product": {
                "title": "",
                "price": 10.0,
                "description": "Product with empty title",
                "image": "https://example.com/empty.jpg",
                "category": "electronics",
            },
            "long_title_product": {
                "title": "x" * 1000,
                "price": 10.0,
                "description": "Product with very long title",
                "image": "https://example.com/long.jpg",
                "category": "electronics",
            },
            "special_chars_product": {
                "title": "Product with <script>alert('xss')</script> & \"quotes\"",
                "price": 10.0,
                "description": "Product with special characters",
                "image": "https://example.com/special.jpg",
                "category": "electronics",
            },
        }

    def generate_pagination_params(
        self,
        limit: int | None = None,
        sort: str | None = None,
    ) -> dict[str, Any]:
        """Generate pagination query parameters."""
        params: dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        if sort is not None:
            params["sort"] = sort
        return params

    def generate_uuid(self) -> str:
        """Generate a UUID string."""
        import uuid

        return str(uuid.uuid4())

    def generate_hex_color(self) -> str:
        """Generate a random hex color code."""
        return f"#{self._fake.random_int(0, 0xFFFFFF):06x}"

    def generate_ipv4(self) -> str:
        """Generate a random IPv4 address."""
        return self._fake.ipv4()

    def generate_mac_address(self) -> str:
        """Generate a random MAC address."""
        return self._fake.mac_address()

    def generate_credit_card(self) -> dict[str, str]:
        """Generate fake credit card data."""
        return {
            "number": self._fake.credit_card_number(),
            "exp_month": str(self._fake.credit_card_exp_month()),
            "exp_year": str(self._fake.credit_card_exp_year()),
            "cvv": str(self._fake.random_int(100, 999)),
            "holder": self._fake.name(),
        }

    def generate_person_with_ssn(self) -> dict[str, str]:
        """Generate a person with SSN (US only)."""
        return {
            "name": self._fake.name(),
            "ssn": self._fake.ssn(),
            "date_of_birth": self._fake.date_of_birth().isoformat(),
            "address": self._fake.address().replace("\n", ", "),
        }

    def generate_company(self) -> dict[str, str]:
        """Generate company information."""
        return {
            "name": self._fake.company(),
            "catch_phrase": self._fake.catch_phrase(),
            "bs": self._fake.bs(),
            "email": self._fake.company_email(),
            "url": self._fake.company_url(),
        }

    def generate_job(self) -> dict[str, str]:
        """Generate job information."""
        return {
            "title": self._fake.job(),
            "company": self._fake.company(),
            "department": self._fake.random_element(
                [
                    "Engineering",
                    "Marketing",
                    "Sales",
                    "HR",
                    "Finance",
                    "Operations",
                    "Customer Support",
                    "Product",
                ]
            ),
        }

    def generate_file_upload(self) -> dict[str, Any]:
        """Generate file upload test data."""
        return {
            "filename": self._fake.file_name(),
            "content_type": self._fake.mime_type(),
            "size": self._fake.random_int(1, 10 * 1024 * 1024),
            "content": self._fake.text(max_nb_chars=1000),
        }

    def generate_api_key(self, length: int = 32) -> str:
        """Generate a random API key."""
        return "".join(self._fake.random_choices(string.ascii_letters + string.digits, length=length))

    def generate_password_variants(self) -> dict[str, str]:
        """Generate various password types for testing."""
        return {
            "simple": self._fake.password(length=8),
            "strong": self._fake.password(length=16, special_chars=True),
            "numeric": "".join(self._fake.random_choices(string.digits, length=12)),
            "alphanumeric": self._fake.password(length=12, digits=True, upper_case=True, lower_case=True),
            "with_special": f"P@ssw0rd!{self._fake.random_int(100, 999)}",
            "empty": "",
            "single_char": "a",
        }

    def generate_edge_case_strings(self) -> dict[str, str]:
        """Generate edge case strings for boundary testing."""
        return {
            "empty": "",
            "single_space": " ",
            "whitespace_only": "   \t\n   ",
            "newline": "\n",
            "tab": "\t",
            "null_byte": "\x00",
            "unicode": "こんにちは世界",
            "emoji": "🚀✨🎉",
            "sql_injection": "'; DROP TABLE users; --",
            "xss": "<script>alert('xss')</script>",
            "very_long": "x" * 10000,
            "mixed": "Normal text with 123 numbers and !@#$ symbols",
        }

    def generate_date_ranges(self) -> dict[str, tuple[str, str]]:
        """Generate various date ranges for testing."""
        return {
            "past_week": (
                self.date_between("-7d", "today"),
                self.date_between("-7d", "today"),
            ),
            "past_month": (
                self.date_between("-30d", "today"),
                self.date_between("-30d", "today"),
            ),
            "future_week": (
                self.date_between("today", "+7d"),
                self.date_between("today", "+7d"),
            ),
            "future_month": (
                self.date_between("today", "+30d"),
                self.date_between("today", "+30d"),
            ),
            "wide_range": (
                self.date_between("-365d", "today"),
                self.date_between("today", "+365d"),
            ),
            "single_day": (
                self.date_between("today", "today"),
                self.date_between("today", "today"),
            ),
        }

    def generate_numeric_ranges(self) -> dict[str, tuple[float, float]]:
        """Generate numeric ranges for boundary testing."""
        return {
            "zero_to_one": (0.0, 1.0),
            "negative_to_positive": (-1000.0, 1000.0),
            "min_float": (0.01, 0.99),
            "max_float": (999999.99, 9999999.99),
            "integer_range": (1.0, 100.0),
            "very_large": (1e10, 1e15),
            "very_small": (1e-10, 1e-5),
        }

    def generate_string_lengths(self) -> dict[str, str]:
        """Generate strings of various lengths for boundary testing."""
        return {
            "empty": "",
            "1_char": "a",
            "10_chars": "a" * 10,
            "100_chars": "a" * 100,
            "1000_chars": "a" * 1000,
            "10000_chars": "a" * 10000,
        }

    def generate_list_sizes(self) -> dict[str, list[Any]]:
        """Generate lists of various sizes for testing."""
        return {
            "empty": [],
            "single_item": [1],
            "small": list(range(10)),
            "medium": list(range(100)),
            "large": list(range(1000)),
        }

    def generate_special_characters(self) -> str:
        """Generate string with special characters."""
        special = "!@#$%^&*()_+-=[]{}|;:,.<>?/~`"
        return "".join(self._fake.random_choices(special, length=20))

    def generate_case_variations(self, text: str) -> dict[str, str]:
        """Generate case variations of text."""
        return {
            "lower": text.lower(),
            "upper": text.upper(),
            "title": text.title(),
            "swap": text.swapcase(),
            "original": text,
        }

    def generate_url_variations(self) -> dict[str, str]:
        """Generate URL variations for testing."""
        base = self._fake.url()
        return {
            "http": base.replace("https://", "http://"),
            "https": base,
            "with_port": f"{base}:{self._fake.random_int(8000, 9999)}",
            "with_path": f"{base}/{self._fake.word()}",
            "with_query": f"{base}?{self._fake.word()}={self._fake.word()}",
            "with_fragment": f"{base}#{self._fake.word()}",
            "trailing_slash": f"{base}/",
            "no_protocol": base.replace("https://", ""),
        }

    def generate_json_payload(self, depth: int = 3) -> dict[str, Any]:
        """Generate a nested JSON payload for testing."""
        if depth <= 0:
            return self.generate_product_payload()

        return {
            "id": self.random_int(1, 1000),
            "name": self._fake.name(),
            "active": self.random_bool(),
            "score": self.random_float(0, 100),
            "tags": [self._fake.word() for _ in range(self.random_int(1, 5))],
            "nested": self.generate_json_payload(depth - 1),
        }

    def generate_query_string(self, num_params: int = 5) -> str:
        """Generate a query string with random parameters."""
        params = [f"{self._fake.word()}={self._fake.word()}" for _ in range(num_params)]
        return "&".join(params)

    def generate_form_data(self) -> dict[str, Any]:
        """Generate form data for POST requests."""
        return {
            "username": self.username(),
            "email": self.email(),
            "password": self.password(),
            "confirm_password": self.password(),
            "first_name": self.first_name(),
            "last_name": self.last_name(),
            "phone": self.phone_number(),
            "address": self.address().replace("\n", ", "),
            "city": self.city(),
            "state": self.state(),
            "zip": self.postal_code(),
            "country": self.country(),
        }

    def generate_graphql_query(self) -> dict[str, Any]:
        """Generate GraphQL query and variables."""
        return {
            "query": """
                query GetUser($id: ID!) {
                    user(id: $id) {
                        id
                        name
                        email
                    }
                }
            """,
            "variables": {"id": str(self.random_int(1, 100))},
        }

    def generate_graphql_mutation(self) -> dict[str, Any]:
        """Generate GraphQL mutation and variables."""
        return {
            "query": """
                mutation CreateUser($input: UserInput!) {
                    createUser(input: $input) {
                        id
                        name
                        email
                    }
                }
            """,
            "variables": {"input": self.generate_form_data()},
        }

    def generate_email_with_domain(self, domain: str = "example.com") -> str:
        """Generate an email address with a specific domain."""
        local_part = self._fake.user_name()
        return f"{local_part}@{domain}"

    def generate_phone_e164(self, country_code: str = "1") -> str:
        """Generate a phone number in E.164 format."""
        number = self._fake.numerify("##########")
        return f"+{country_code}{number}"

    def generate_iso_timestamp(self) -> str:
        """Generate current timestamp in ISO 8601 format with timezone."""
        from datetime import datetime, timezone

        return datetime.now(timezone.utc).isoformat()

    def generate_iso_date(self) -> str:
        """Generate current date in ISO 8601 format."""
        from datetime import date

        return date.today().isoformat()
