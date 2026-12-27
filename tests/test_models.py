from typing import Annotated

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import (
    BaseModel,
    EmailStr,
    TypeAdapter,
    ValidationError,
)

from stringent import Format
from tests.sample_models import Info, Record
from tests.strategies import field_text


def test_adapter_with_pattern() -> None:
    """Test that BaseModel.model_validate() works with a provided pattern."""

    class SimpleRecord(BaseModel):
        id: int
        name: str
        age: int

    # Parse with explicit pattern
    record = SimpleRecord.model_validate(Format("{id} | {name} | {age}").parse("1 | Alice | 30"))
    assert record.id == 1
    assert record.name == "Alice"
    assert record.age == 30


def test_adapter_with_annotation() -> None:
    """Validate a standalone record with parser metadata."""

    class SimpleRecord(BaseModel):
        id: int
        name: str
        age: int

    simple_record_adapter = TypeAdapter(Annotated[SimpleRecord, Format("{id} | {name} | {age}")])

    record = simple_record_adapter.validate_python("2 | Bob | 25")
    assert record.id == 2
    assert record.name == "Bob"
    assert record.age == 25


def test_adapter_with_nested_parsing() -> None:
    """A standalone adapter and a nested field can each define a parser."""

    class RecordWithNested(BaseModel):
        id: int
        info: Annotated[Info, Format("{name} | {age} | {city}")]
        email: EmailStr

    record_with_nested_adapter = TypeAdapter(
        Annotated[RecordWithNested, Format("{id} || {info} || {email}")]
    )

    # Parse - the info field should be automatically parsed from string
    # The pattern matches: id="1", info="Alice | 30 | NYC", email="alice@example.com"
    record = record_with_nested_adapter.validate_python(
        "1 || Alice | 30 | NYC || alice@example.com"
    )
    assert record.id == 1
    assert record.info.name == "Alice"
    assert record.info.age == 30
    assert record.info.city == "NYC"
    assert record.email == "alice@example.com"


def test_adapter_no_pattern_error() -> None:
    """Test that BaseModel.model_validate() raises error when no pattern is provided."""

    class SimpleRecord(BaseModel):
        id: int
        name: str

    with pytest.raises(ValidationError):
        SimpleRecord.model_validate("1 | Alice")


def test_adapter_invalid_string() -> None:
    """The adapter reports a mismatch as a validation error."""

    class SimpleRecord(BaseModel):
        id: int
        name: str
        age: int

    simple_record_adapter = TypeAdapter(Annotated[SimpleRecord, Format("{id} | {name} | {age}")])

    with pytest.raises(ValidationError, match="does not match pattern"):
        simple_record_adapter.validate_python("invalid string")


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


class Profile(BaseModel):
    name: str
    age: int
    city: str


profile_adapter = TypeAdapter(Annotated[Profile, Format("{name}|{age}|{city}")])


class Envelope(BaseModel):
    id: int
    info: Annotated[Info, Format("{name}|{age}|{city}")]
    email: str


@given(field_text, st.integers(), field_text, st.text())
def test_nested_and_root_text_validation(name: str, age: int, city: str, email: str) -> None:
    text = f"{name}|{age}|{city}"
    fields = {"name": name.strip(), "age": age, "city": city.strip()}
    profile = profile_adapter.validate_python(text)
    assert profile.model_dump() == fields
    assert profile_adapter.validate_python(fields) == profile
    data = {"id": 1, "info": text, "email": email}
    assert Envelope.model_validate(data).model_dump() == {**data, "info": fields}
    with pytest.raises(ValidationError) as caught:
        profile_adapter.validate_python(f"{name}|bad|{city}")
    assert [(e["loc"], e["type"]) for e in caught.value.errors()] == [(("age",), "int_parsing")]
