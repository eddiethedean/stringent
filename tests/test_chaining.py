from typing import Annotated, Literal

import pytest
from pydantic import EmailStr

from stringent import Chain, Format, Json, ParsableModel, ParseConfigError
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


def test_chained_pattern_or_with_invalid_type() -> None:
    """Test that Chain.__or__ with invalid_type returns NotImplemented."""

    pattern1 = Format("{name} | {age}")
    pattern2 = Format("{name} {age}")
    chained = pattern1 | pattern2

    # Call __or__ directly to test the NotImplemented path
    result = chained.__or__("invalid")  # type: ignore[operator]  # str is not Format or Chain
    assert result is NotImplemented


def test_chained_pattern_ror_with_invalid_type() -> None:
    """Test that Chain.__ror__ with invalid_type returns NotImplemented."""

    pattern1 = Format("{name} | {age}")
    pattern2 = Format("{name} {age}")
    chained = pattern1 | pattern2

    # Call __ror__ directly to test the NotImplemented path
    result = chained.__ror__("invalid")  # str is not Format or Chain
    assert result is NotImplemented


def test_chained_pattern_empty_list() -> None:
    """Test that Chain raises ValueError for empty patterns list."""

    with pytest.raises(ParseConfigError, match="requires at least one pattern"):
        Chain([])


def test_chained_pattern_type_error() -> None:
    """Test that Chain.parse raises TypeError for non-string values."""
    pattern1 = Format("{name} | {age}")
    pattern2 = Format("{name} {age}")
    chained = pattern1 | pattern2

    with pytest.raises(TypeError, match="Expected string"):
        chained.parse(None)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="Expected string"):
        chained.parse(123)  # type: ignore[arg-type]


def test_chained_pattern_or_with_parse_pattern() -> None:
    """Test that Chain.__or__ with Format works correctly."""

    pattern1 = Format("{name}")
    pattern2 = Format("{age}")
    pattern3 = Format("{city}")
    chained = pattern1 | pattern2

    # Call __or__ directly to test the valid path
    result = chained.__or__(pattern3)
    assert isinstance(result, Chain)
    assert len(result.patterns) == 3
    assert result.patterns[0] == pattern1
    assert result.patterns[1] == pattern2
    assert result.patterns[2] == pattern3


def test_chained_pattern_or_with_chained_pattern() -> None:
    """Test that Chain.__or__ with Chain works correctly."""

    pattern1 = Format("{name}")
    pattern2 = Format("{age}")
    pattern3 = Format("{city}")
    pattern4 = Format("{id}")
    chained1 = pattern1 | pattern2
    chained2 = pattern3 | pattern4

    # Call __or__ directly to test the valid path
    result = chained1.__or__(chained2)
    assert isinstance(result, Chain)
    assert len(result.patterns) == 4
    assert result.patterns[0] == pattern1
    assert result.patterns[1] == pattern2
    assert result.patterns[2] == pattern3
    assert result.patterns[3] == pattern4


def test_chained_pattern_ror_with_parse_pattern() -> None:
    """Test that Chain.__ror__ with Format works correctly."""

    pattern1 = Format("{name}")
    pattern2 = Format("{age}")
    pattern3 = Format("{city}")
    chained = pattern1 | pattern2

    # Call __ror__ directly: chained.__ror__(pattern3) means pattern3 | chained
    result = chained.__ror__(pattern3)
    assert isinstance(result, Chain)
    assert len(result.patterns) == 3
    assert result.patterns[0] == pattern3
    assert result.patterns[1] == pattern1
    assert result.patterns[2] == pattern2


def test_chained_pattern_ror_with_chained_pattern() -> None:
    """Test that Chain.__ror__ with Chain works correctly."""

    pattern1 = Format("{name}")
    pattern2 = Format("{age}")
    pattern3 = Format("{city}")
    pattern4 = Format("{id}")
    chained1 = pattern1 | pattern2
    chained2 = pattern3 | pattern4

    # Call __ror__ directly: chained1.__ror__(chained2) means chained2 | chained1
    result = chained1.__ror__(chained2)
    assert isinstance(result, Chain)
    assert len(result.patterns) == 4
    assert result.patterns[0] == pattern3
    assert result.patterns[1] == pattern4
    assert result.patterns[2] == pattern1
    assert result.patterns[3] == pattern2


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


def test_chained_pattern_type_error_non_parse_pattern() -> None:
    """Test that Chain raises TypeError for non-Format instances."""

    pattern1 = Format("{name}")
    # Try to create with a non-Format
    with pytest.raises(TypeError, match="All patterns must implement Parser"):
        Chain([pattern1, "not a pattern"])  # type: ignore[list-item]
