from typing import Annotated

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import EmailStr, ValidationError

from stringent import Format, ParsableModel
from tests.sample_models import Info, Record
from tests.strategies import field_text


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


@pytest.mark.parametrize(
    "raw", [{"name": "Alice", "age": 30, "city": "NYC"}, "Alice | 30 | NYC", "Alice 30 NYC"]
)
def test_nested_input_representations(raw: object) -> None:
    data = {"id": 1, "info": raw, "email": "alice@example.com", "status": "Active"}
    record = Record(**data)  # type: ignore[arg-type]
    assert record.model_dump() == {**data, "info": {"name": "Alice", "age": 30, "city": "NYC"}}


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


class Profile(ParsableModel):
    parser = Format("{name}|{age}|{city}")
    name: str
    age: int
    city: str


class Envelope(ParsableModel):
    id: int
    info: Annotated[Info, Format("{name}|{age}|{city}")]
    email: str


@given(field_text, st.integers(), field_text, st.text())
def test_nested_and_root_text_validation(name: str, age: int, city: str, email: str) -> None:
    text = f"{name}|{age}|{city}"
    fields = {"name": name.strip(), "age": age, "city": city.strip()}
    profile = Profile.model_validate(text)
    assert profile.model_dump() == fields
    assert Profile.model_validate(fields) == profile
    data = {"id": 1, "info": text, "email": email}
    assert Envelope.model_validate(data).model_dump() == {**data, "info": fields}
    with pytest.raises(ValidationError) as caught:
        Profile.model_validate(f"{name}|bad|{city}")
    assert [(e["loc"], e["type"]) for e in caught.value.errors()] == [(("age",), "int_parsing")]
