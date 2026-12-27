from typing import Annotated, Literal

import pytest
from pydantic import EmailStr

from stringent import Format, Json, ParsableModel, Parser
from tests.sample_models import Info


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

    class RecordWithJsonInfo(ParsableModel):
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


def test_chained_pattern_type_error() -> None:
    """Test that a composed parser raises TypeError for non-string values."""
    pattern1 = Format("{name} | {age}")
    pattern2 = Format("{name} {age}")
    chained = pattern1 | pattern2

    with pytest.raises(TypeError, match="Expected string"):
        chained.parse(None)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="Expected string"):
        chained.parse(123)  # type: ignore[arg-type]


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


def test_json_parsable_model_with_chained_parse_json() -> None:
    """Test that ParsableModel works with chained patterns including Json()."""
    from pydantic import BaseModel

    class Info(BaseModel):
        name: str
        age: int
        city: str

    class User(ParsableModel):
        parser = Json()
        id: int
        info: Annotated[Info, Json() | Format("{name} | {age} | {city}")]
        email: str

    # Test with JSON string in field (should use Json())
    json_str = (
        '{"id": 1, "info": "{\\"name\\": \\"Alice\\", \\"age\\": 30, '
        '\\"city\\": \\"NYC\\"}", "email": "alice@example.com"}'
    )
    user1 = User.model_validate(json_str)
    assert user1.info.name == "Alice"
    assert user1.info.age == 30
    assert user1.info.city == "NYC"

    # Test with pattern string in field (should use Format())
    json_str2 = '{"id": 2, "info": "Bob | 25 | Chicago", "email": "bob@example.com"}'
    user2 = User.model_validate(json_str2)
    assert user2.info.name == "Bob"
    assert user2.info.age == 25
    assert user2.info.city == "Chicago"
