import pytest
from pydantic import ValidationError

from stringent import Chain, Format
from tests.sample_models import Record


def test_parse_dict_input() -> None:
    """Test parsing when input is already a dictionary."""
    data = {
        "id": 1,
        "info": {"name": "Alice", "age": 30, "city": "New York"},
        "email": "alice@example.com",
        "status": "Active",
    }
    record = Record(**data)  # type: ignore[arg-type]
    assert record.id == 1
    assert record.info.name == "Alice"
    assert record.info.age == 30
    assert record.info.city == "New York"
    assert record.email == "alice@example.com"
    assert record.status == "Active"


def test_parse_pipe_separated_string() -> None:
    """Test parsing pipe-separated string."""
    data = {
        "id": 3,
        "info": "Charlie | 27 | Chicago",
        "email": "charlie@example.com",
        "status": "Active",
    }
    record = Record(**data)  # type: ignore[arg-type]
    assert record.id == 3
    assert record.info.name == "Charlie"
    assert record.info.age == 27
    assert record.info.city == "Chicago"


def test_parse_space_separated_string() -> None:
    """Test parsing space-separated string."""
    data = {
        "id": 5,
        "info": "Eve 35 Dallas",
        "email": "eve@example.com",
        "status": "Inactive",
    }
    record = Record(**data)  # type: ignore[arg-type]
    assert record.id == 5
    assert record.info.name == "Eve"
    assert record.info.age == 35
    assert record.info.city == "Dallas"


def test_parse_invalid_string() -> None:
    """Test that invalid strings raise validation errors."""
    data = {
        "id": 1,
        "info": "Invalid format",
        "email": "test@example.com",
        "status": "Active",
    }
    with pytest.raises(ValidationError):
        Record(**data)  # type: ignore[arg-type]


def test_parse_pattern_single() -> None:
    """Test single parse pattern."""
    pattern = Format("{name} | {age} | {city}")
    result = pattern.parse("John | 25 | NYC")
    assert result == {"name": "John", "age": "25", "city": "NYC"}


def test_parse_with_extra_spaces() -> None:
    """Test that extra spaces are handled correctly."""
    pattern = Format("{name} | {age} | {city}")
    result = pattern.parse("  John  |  25  |  NYC  ")
    assert result == {"name": "John", "age": "25", "city": "NYC"}


def test_parse_pattern_or_with_invalid_type() -> None:
    """Test that Format.__or__ with invalid_type returns NotImplemented."""

    pattern = Format("{name}")
    # Call __or__ directly to test the NotImplemented path
    result = pattern.__or__(42)  # type: ignore[operator]  # int is not a Format
    assert result is NotImplemented


def test_parse_pattern_ror_with_invalid_type() -> None:
    """Test that Format.__ror__ with invalid_type returns NotImplemented."""

    pattern = Format("{name}")
    # Call __ror__ directly to test the NotImplemented path
    result = pattern.__ror__(42)  # int is not a Format
    assert result is NotImplemented


def test_parse_pattern_type_error() -> None:
    """Test that Format.parse raises TypeError for non-string values."""
    pattern = Format("{name} | {age}")

    with pytest.raises(TypeError, match="Expected string"):
        pattern.parse(None)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="Expected string"):
        pattern.parse(123)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="Expected string"):
        pattern.parse({"name": "Alice"})  # type: ignore[arg-type]


def test_parse_pattern_ror_with_valid_type() -> None:
    """Test that Format.__ror__ with valid Format works correctly."""
    pattern1 = Format("{name}")
    pattern2 = Format("{age}")

    # Call __ror__ directly: pattern2.__ror__(pattern1) means pattern1 | pattern2
    result = pattern2.__ror__(pattern1)

    assert isinstance(result, Chain)
    assert len(result.patterns) == 2
    assert result.patterns[0] == pattern1
    assert result.patterns[1] == pattern2


def test_parse_with_non_string_values() -> None:
    """Test that non-string values in parse results are preserved correctly."""

    # The Format.parse method should handle non-string values
    # Since parse library returns strings by default, we test the isinstance check
    # by creating a pattern that returns strings with whitespace
    pattern = Format("{name} is {age} years old")

    # Test with a value that has whitespace (string case)
    result = pattern.parse("Alice is 30 years old")
    assert isinstance(result["age"], str)
    assert result["age"] == "30"

    # Test that strings are stripped correctly
    result2 = pattern.parse("  Bob  is  25  years old")
    assert result2["name"] == "Bob"  # Should be stripped
    assert result2["age"] == "25"  # Should be stripped
