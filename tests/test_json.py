import json
from typing import Annotated, Any

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import (
    BaseModel,
    EmailStr,
    TypeAdapter,
    ValidationError,
)
from pydantic_core import from_json

from stringent import Format, Json, ParseMismatch, Regex
from tests.sample_models import Info


def test_json_pattern_standalone() -> None:
    """Test that the JSON parse pattern works on its own."""
    pattern = Json()
    result = pattern.parse('{"name": "Alice", "age": 30, "city": "NYC"}')
    assert result == {"name": "Alice", "age": 30, "city": "NYC"}


class PlainRecord(BaseModel):
    id: int
    name: str
    age: int


def test_model_validate_json_without_a_parser() -> None:
    text = '{"id": 1, "name": "Alice", "age": 30}'
    assert PlainRecord.model_validate_json(text) == PlainRecord(id=1, name="Alice", age=30)
    with pytest.raises(ValidationError) as caught:
        PlainRecord.model_validate_json("not valid json")
    assert caught.value.errors()[0]["type"] == "json_invalid"


def test_json_document_with_nested_parsing() -> None:
    """Test that BaseModel.model_validate_json() works with nested parse patterns."""

    class RecordWithNested(BaseModel):
        id: int
        info: Annotated[Info, Format("{name} | {age} | {city}")]
        email: EmailStr

    json_str = '{"id": 1, "info": "Alice | 30 | NYC", "email": "alice@example.com"}'
    record = RecordWithNested.model_validate_json(json_str)
    assert record.id == 1
    assert record.info.name == "Alice"
    assert record.info.age == 30
    assert record.info.city == "NYC"
    assert record.email == "alice@example.com"


class JsonUser(BaseModel):
    name: str
    age: int


json_user_adapter = TypeAdapter(Annotated[JsonUser, Json()])


def test_json_user_representations() -> None:
    text = '{"name": "Alice", "age": 30}'
    expected = JsonUser(name="Alice", age=30)
    assert json_user_adapter.validate_python(text) == expected
    assert json_user_adapter.validate_json(text) == expected
    assert json_user_adapter.validate_python(json.loads(text)) == expected


@pytest.mark.parametrize("as_json", [False, True])
def test_json_model_with_nested_format(as_json: bool) -> None:
    class User(BaseModel):
        id: int
        info: Annotated[Info, Format("{name} | {age} | {city}")]
        email: str

    user_adapter = TypeAdapter(Annotated[User, Json()])

    data = {"id": 1, "info": "Alice | 30 | NYC", "email": "alice@example.com"}
    user = user_adapter.validate_python(json.dumps(data) if as_json else data)
    assert user.model_dump() == {**data, "info": {"name": "Alice", "age": 30, "city": "NYC"}}


def test_json_with_parse_json_field() -> None:
    """Test that BaseModel works with Json() field pattern."""

    class Info(BaseModel):
        name: str
        age: int

    class User(BaseModel):
        id: int
        info: Annotated[Info, Json()]
        email: str

    user_adapter = TypeAdapter(Annotated[User, Json()])

    # Top-level JSON with nested JSON string field
    json_str = (
        '{"id": 1, "info": "{\\"name\\": \\"Alice\\", \\"age\\": 30}", '
        '"email": "alice@example.com"}'
    )
    user = user_adapter.validate_python(json_str)
    assert user.id == 1
    assert user.info.name == "Alice"
    assert user.info.age == 30
    assert user.email == "alice@example.com"


def test_explicit_annotation_on_subclass() -> None:
    """Test that BaseModel inheritance works correctly."""

    class BaseUser(BaseModel):
        name: str
        age: int

    class DerivedUser(BaseUser):
        email: str

    # Should work with JSON string
    json_str = '{"name": "Alice", "age": 30, "email": "alice@example.com"}'
    user = TypeAdapter(Annotated[DerivedUser, Json()]).validate_python(json_str)
    assert user.name == "Alice"
    assert user.age == 30
    assert user.email == "alice@example.com"


def test_json_with_parser() -> None:
    """Test that BaseModel works with parser (should prioritize JSON)."""

    class User(BaseModel):
        name: str
        age: int

    user_adapter = TypeAdapter(Annotated[User, Json() | Format("{name} | {age}")])

    # JSON string should be parsed as JSON (not pattern)
    json_str = '{"name": "Alice", "age": 30}'
    user = user_adapter.validate_python(json_str)
    assert user.name == "Alice"
    assert user.age == 30

    # Pattern string should still work via model_validate with dict
    assert user_adapter.validate_python("Bob | 25").age == 25
    user2 = user_adapter.validate_python({"name": "Bob", "age": 25})
    assert user2.name == "Bob"
    assert user2.age == 25


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_json_constants_are_mismatches(constant: str) -> None:
    class Record(BaseModel):
        n: float

    record_adapter = TypeAdapter(Annotated[Record, Json()])

    text = '{"n":' + constant + "}"
    with pytest.raises(ParseMismatch):
        Json().parse(text)
    assert (Json() | Format("{raw}")).parse(text) == {"raw": text}
    with pytest.raises(ValidationError) as caught:
        record_adapter.validate_python(text)
    assert caught.value.errors()[0]["type"] == "parse_mismatch"
    assert Json().parse('{"n":"' + constant + '"}') == {"n": constant}


scalar = (
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text()
)
json_value = st.recursive(
    scalar,
    lambda children: (
        st.lists(children, max_size=4) | st.dictionaries(st.text(), children, max_size=4)
    ),
    max_leaves=16,
)
objects = st.dictionaries(st.text(), json_value, max_size=5)
adapter = TypeAdapter(Annotated[dict[str, Any], Json()])


@given(objects, st.booleans())
@example({}, False)
@example({"世界": [None, True, {"🚀": [0, 1.0, "1"]}]}, True)
def test_json_object_round_trip(data: dict[str, Any], ascii_only: bool) -> None:
    text = json.dumps(data, ensure_ascii=ascii_only, allow_nan=False)
    result = Json().parse(text)
    assert result == from_json(text, allow_inf_nan=False) == data
    # Python equality alone would accept a boolean in place of 1.
    assert json.dumps(result, sort_keys=True) == json.dumps(data, sort_keys=True)
    assert adapter.validate_python(text) == data


def assert_mismatch(text: str) -> None:
    with pytest.raises(ParseMismatch):
        Json().parse(text)
    assert (Json() | Regex(r"(?s)(?P<raw>.*)")).parse(text) == {"raw": text.strip()}
    for validate in (json_user_adapter.validate_python, adapter.validate_python):
        with pytest.raises(ValidationError) as exc:
            validate(text)
        assert exc.value.errors()[0]["type"] == "parse_mismatch"


@given(scalar | st.lists(json_value, max_size=5))
@example([])
@example([{"name": "Alice", "age": 30}])
@example(None)
@example("text")
@example(True)
@example(42)
def test_json_non_objects_can_fall_back(value: Any) -> None:
    assert_mismatch(json.dumps(value))


@given(objects)
def test_truncated_and_trailing_json(data: dict[str, Any]) -> None:
    text = json.dumps(data)
    assert_mismatch(text[:-1])
    assert_mismatch(text + " {}")


@pytest.mark.parametrize("text", ["", "   ", "not JSON", "{invalid json", '{"x": 1, age: 30}'])
def test_json_malformed_input(text: str) -> None:
    assert_mismatch(text)


@pytest.mark.parametrize("text", ['{"x":"\ud800"}', r'{"x":"\ud800"}', r'{"x":"\udfff"}'])
def test_invalid_unicode_is_a_mismatch(text: str) -> None:
    with pytest.raises(ParseMismatch):
        Json().parse(text)
