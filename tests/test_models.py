from typing import Annotated

import pytest
from pydantic import EmailStr, ValidationError

from stringent import Format, ParsableModel
from tests.sample_models import Info


def test_parsable_model_parse_with_pattern() -> None:
    """Test that ParsableModel.model_validate() works with a provided pattern."""

    class SimpleRecord(ParsableModel):
        id: int
        name: str
        age: int

    # Parse with explicit pattern
    record = SimpleRecord.model_validate(Format("{id} | {name} | {age}").parse("1 | Alice | 30"))
    assert record.id == 1
    assert record.name == "Alice"
    assert record.age == 30


def test_parsable_model_parse_with_class_pattern() -> None:
    """Test that ParsableModel.model_validate() works with parser class attribute."""

    class SimpleRecord(ParsableModel):
        parser = Format("{id} | {name} | {age}")
        id: int
        name: str
        age: int

    # Parse using class-defined pattern
    record = SimpleRecord.model_validate("2 | Bob | 25")
    assert record.id == 2
    assert record.name == "Bob"
    assert record.age == 25


def test_parsable_model_parse_with_nested_parsing() -> None:
    """Test that ParsableModel.model_validate() works with nested parse patterns."""

    class RecordWithNested(ParsableModel):
        # Use a different delimiter for the outer pattern to avoid conflicts
        parser = Format("{id} || {info} || {email}")
        id: int
        info: Annotated[Info, Format("{name} | {age} | {city}")]
        email: EmailStr

    # Parse - the info field should be automatically parsed from string
    # The pattern matches: id="1", info="Alice | 30 | NYC", email="alice@example.com"
    record = RecordWithNested.model_validate("1 || Alice | 30 | NYC || alice@example.com")
    assert record.id == 1
    assert record.info.name == "Alice"
    assert record.info.age == 30
    assert record.info.city == "NYC"
    assert record.email == "alice@example.com"


def test_parsable_model_parse_no_pattern_error() -> None:
    """Test that ParsableModel.model_validate() raises error when no pattern is provided."""

    class SimpleRecord(ParsableModel):
        id: int
        name: str

    with pytest.raises(ValidationError):
        SimpleRecord.model_validate("1 | Alice")


def test_parsable_model_parse_invalid_string() -> None:
    """Test that ParsableModel.model_validate() raises error when string doesn't match pattern."""

    class SimpleRecord(ParsableModel):
        parser = Format("{id} | {name} | {age}")
        id: int
        name: str
        age: int

    with pytest.raises(ValidationError, match="does not match pattern"):
        SimpleRecord.model_validate("invalid string")
