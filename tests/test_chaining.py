from typing import Annotated, Any, Literal

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import (
    BaseModel,
    EmailStr,
    TypeAdapter,
    ValidationError,
)

from stringent import (
    Format,
    Json,
    ParseConfigError,
    ParseConversionError,
    ParseLimitError,
    Parser,
    PatternSyntaxError,
)
from tests.sample_models import Info
from tests.strategies import field_text


def test_parse_pattern_chaining() -> None:
    """Test that pattern chaining works correctly."""
    pattern1 = Format("{name} | {age}")
    pattern2 = Format("{name} {age}")
    chained = pattern1 | pattern2

    # First pattern should match
    result1 = chained.parse("Alice | 30")
    assert result1 == {"name": "Alice", "age": "30"}

    # Second pattern should match if first fails
    result2 = chained.parse("Bob 25")
    assert result2 == {"name": "Bob", "age": "25"}


def test_json_pattern_chained_in_model_field() -> None:
    """Test that Json() can be chained for model fields."""

    class RecordWithJsonInfo(BaseModel):
        id: int
        info: Annotated[
            Info, Json() | Format("{name} | {age} | {city}") | Format("{name} {age} {city}")
        ]
        email: EmailStr
        status: Literal["Active", "Inactive"]

    data = {
        "id": 8,
        "info": '{"name": "Joe", "age": 55, "city": "Tampa"}',
        "email": "joe@example.com",
        "status": "Active",
    }
    record = RecordWithJsonInfo(**data)  # type: ignore[arg-type]
    assert record.id == 8
    assert record.info.name == "Joe"
    assert record.info.age == 55
    assert record.info.city == "Tampa"
    assert record.email == "joe@example.com"
    assert record.status == "Active"


def test_chaining_rejects_non_parsers() -> None:
    parser = Format("{id}") | Json()
    with pytest.raises(TypeError):
        parser | "bad"  # type: ignore[operator]
    with pytest.raises(TypeError):
        "bad" | parser  # type: ignore[operator]


def test_composing_chains_preserves_order() -> None:
    first = Format("x={x}")
    second = Format("y={y}")
    third = Format("z={z}")
    last = Format("{fallback}")
    parser = (first | second) | (third | last)
    assert isinstance(parser, Parser)
    assert parser == first | second | third | last
    for key in "xyz":
        assert parser.parse(f"{key}=42") == {key: "42"}
    assert parser.parse("other") == {"fallback": "other"}


def test_standalone_chained_json() -> None:
    """Test that BaseModel works with chained patterns including Json()."""

    class Info(BaseModel):
        name: str
        age: int
        city: str

    class User(BaseModel):
        id: int
        info: Annotated[Info, Json() | Format("{name} | {age} | {city}")]
        email: str

    user_adapter = TypeAdapter(Annotated[User, Json()])

    # Test with JSON string in field (should use Json())
    json_str = (
        '{"id": 1, "info": "{\\"name\\": \\"Alice\\", \\"age\\": 30, '
        '\\"city\\": \\"NYC\\"}", "email": "alice@example.com"}'
    )
    user1 = user_adapter.validate_python(json_str)
    assert user1.info.name == "Alice"
    assert user1.info.age == 30
    assert user1.info.city == "NYC"

    # Test with pattern string in field (should use Format())
    json_str2 = '{"id": 2, "info": "Bob | 25 | Chicago", "email": "bob@example.com"}'
    user2 = user_adapter.validate_python(json_str2)
    assert user2.info.name == "Bob"
    assert user2.info.age == 25
    assert user2.info.city == "Chicago"


@pytest.mark.parametrize(
    "error", [ValueError, ParseLimitError, ParseConfigError, PatternSyntaxError]
)
def test_only_mismatches_advance_a_chain(error: type[Exception]) -> None:
    class Custom(Parser):
        def _parse(self, value: str) -> dict[str, Any]:
            raise error("stop")

    with pytest.raises(error, match="stop"):
        (Custom() | Format("{name}")).parse("test")


def test_backend_conversion_errors_stop_fallback() -> None:
    class Event(BaseModel):
        date: Any

    event_adapter = TypeAdapter(Annotated[Event, Format("{date:ti}") | Format("{date}")])

    with pytest.raises(ValidationError) as caught:
        event_adapter.validate_python("2024-02-31")
    with pytest.raises(ParseConversionError):
        (Format("{date:ti}") | Format("{date}")).parse("2024-02-31")
    assert caught.value.errors()[0]["type"] == "parse_conversion"


@given(field_text, st.integers(), field_text)
def test_disjoint_chains_preserve_results(name: str, age: int, city: str) -> None:
    first, second, third = (Format(prefix + "{name}|{age}|{city}") for prefix in ("A:", "B:", "C:"))
    left, right = (first | second) | third, first | (second | third)
    assert left == right
    expected = {"name": name.strip(), "age": str(age), "city": city.strip()}
    for prefix in ("A:", "B:", "C:"):
        text = f"{prefix}{name}|{age}|{city}"
        assert (
            left.parse(text)
            == right.parse(text)
            == (third | second | first).parse(text)
            == expected
        )
