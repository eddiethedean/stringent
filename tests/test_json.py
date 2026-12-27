from typing import Annotated

import pytest
from pydantic import EmailStr, ValidationError

from stringent import Format, Json, ParsableModel
from tests.sample_models import Info


def test_json_pattern_standalone() -> None:
    """Test that the JSON parse pattern works on its own."""
    pattern = Json()
    result = pattern.parse('{"name": "Alice", "age": 30, "city": "NYC"}')
    assert result == {"name": "Alice", "age": 30, "city": "NYC"}


def test_parsable_model_parse_json() -> None:
    """Test that ParsableModel.model_validate_json() works with JSON strings."""

    class SimpleRecord(ParsableModel):
        id: int
        name: str
        age: int

    json_str = '{"id": 1, "name": "Alice", "age": 30}'
    record = SimpleRecord.model_validate_json(json_str)
    assert record.id == 1
    assert record.name == "Alice"
    assert record.age == 30


def test_parsable_model_parse_json_with_nested_parsing() -> None:
    """Test that ParsableModel.model_validate_json() works with nested parse patterns."""

    class RecordWithNested(ParsableModel):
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


def test_parsable_model_parse_json_invalid_json() -> None:
    """Test that ParsableModel.model_validate_json() raises error for invalid JSON."""
    from pydantic import ValidationError

    class SimpleRecord(ParsableModel):
        id: int
        name: str

    # Should raise ValidationError for invalid JSON (Pydantic's error)
    with pytest.raises(ValidationError):
        SimpleRecord.model_validate_json("not valid json")


def test_json_parsable_model_auto_parse() -> None:
    """Test that ParsableModel automatically parses JSON strings."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int
        email: str

    # Test with JSON string via model_validate
    json_str = '{"name": "Alice", "age": 30, "email": "alice@example.com"}'
    user1 = User.model_validate(json_str)
    assert user1.name == "Alice"
    assert user1.age == 30
    assert user1.email == "alice@example.com"

    # Test with model_validate_json
    user2 = User.model_validate_json(json_str)
    assert user2.name == "Alice"
    assert user2.age == 30
    assert user2.email == "alice@example.com"

    # Test with dict (should still work)
    user3 = User.model_validate({"name": "Bob", "age": 25, "email": "bob@example.com"})
    assert user3.name == "Bob"
    assert user3.age == 25
    assert user3.email == "bob@example.com"

    # Test with kwargs (normal Pydantic behavior)
    user4 = User(name="Charlie", age=35, email="charlie@example.com")
    assert user4.name == "Charlie"
    assert user4.age == 35
    assert user4.email == "charlie@example.com"


def test_json_parsable_model_with_nested_parsing() -> None:
    """Test that ParsableModel works with nested parse patterns."""

    from pydantic import BaseModel

    class Info(BaseModel):
        name: str
        age: int
        city: str

    class User(ParsableModel):
        parser = Json()
        id: int
        info: Annotated[Info, Format("{name} | {age} | {city}")]
        email: str

    # JSON string with nested string that needs parsing
    json_str = '{"id": 1, "info": "Alice | 30 | NYC", "email": "alice@example.com"}'
    user = User.model_validate(json_str)
    assert user.id == 1
    assert user.info.name == "Alice"
    assert user.info.age == 30
    assert user.info.city == "NYC"
    assert user.email == "alice@example.com"


def test_json_parsable_model_invalid_json_array() -> None:
    """Test that ParsableModel rejects JSON arrays."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int

    # JSON array should fail (not a dict)
    with pytest.raises(ValidationError):
        User.model_validate('[{"name": "Alice", "age": 30}]')


def test_json_parsable_model_invalid_json_string() -> None:
    """Test that ParsableModel rejects JSON string primitives."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int

    # JSON string primitive should fail
    with pytest.raises(ValidationError):
        User.model_validate('"just a string"')

    # JSON number should fail
    with pytest.raises(ValidationError):
        User.model_validate("42")

    # JSON boolean should fail
    with pytest.raises(ValidationError):
        User.model_validate("true")

    # JSON null should fail
    with pytest.raises(ValidationError):
        User.model_validate("null")


def test_json_parsable_model_malformed_json() -> None:
    """Test that ParsableModel handles malformed JSON gracefully."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int

    # Missing closing brace
    with pytest.raises(ValidationError):
        User.model_validate('{"name": "Alice", "age": 30')

    # Invalid JSON syntax
    with pytest.raises(ValidationError):
        User.model_validate('{"name": "Alice", age: 30}')


def test_json_parsable_model_empty_string() -> None:
    """Test that ParsableModel handles empty strings."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int

    # Empty string should fail (not valid JSON)
    with pytest.raises(ValidationError):
        User.model_validate("")


def test_json_parsable_model_whitespace_string() -> None:
    """Test that ParsableModel handles whitespace-only strings."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int

    # Whitespace-only string should fail (not valid JSON)
    with pytest.raises(ValidationError):
        User.model_validate("   ")


def test_json_parsable_model_with_parse_json_field() -> None:
    """Test that ParsableModel works with Json() field pattern."""
    from pydantic import BaseModel

    class Info(BaseModel):
        name: str
        age: int

    class User(ParsableModel):
        parser = Json()
        id: int
        info: Annotated[Info, Json()]
        email: str

    # Top-level JSON with nested JSON string field
    json_str = (
        '{"id": 1, "info": "{\\"name\\": \\"Alice\\", \\"age\\": 30}", '
        '"email": "alice@example.com"}'
    )
    user = User.model_validate(json_str)
    assert user.id == 1
    assert user.info.name == "Alice"
    assert user.info.age == 30
    assert user.email == "alice@example.com"


def test_json_parsable_model_inheritance() -> None:
    """Test that ParsableModel inheritance works correctly."""

    class BaseUser(ParsableModel):
        parser = Json()
        name: str
        age: int

    class DerivedUser(BaseUser):
        email: str

    # Should work with JSON string
    json_str = '{"name": "Alice", "age": 30, "email": "alice@example.com"}'
    user = DerivedUser.model_validate(json_str)
    assert user.name == "Alice"
    assert user.age == 30
    assert user.email == "alice@example.com"


def test_json_parsable_model_with_parser() -> None:
    """Test that ParsableModel works with parser (should prioritize JSON)."""

    class User(ParsableModel):
        parser = Json() | Format("{name} | {age}")
        name: str
        age: int

    # JSON string should be parsed as JSON (not pattern)
    json_str = '{"name": "Alice", "age": 30}'
    user = User.model_validate(json_str)
    assert user.name == "Alice"
    assert user.age == 30

    # Pattern string should still work via model_validate with dict
    assert User.model_validate("Bob | 25").age == 25
    user2 = User.model_validate({"name": "Bob", "age": 25})
    assert user2.name == "Bob"
    assert user2.age == 25


def test_json_parsable_model_non_json_string_fallback() -> None:
    """Test that ParsableModel falls back gracefully for non-JSON strings."""
    from pydantic import BaseModel

    class Info(BaseModel):
        name: str
        age: int

    class User(ParsableModel):
        parser = Json()
        id: int
        info: Annotated[Info, Format("{name} | {age}")]
        email: str

    # Non-JSON string at top level should fail (not a dict)
    # But field-level parsing should still work if we pass a dict
    data = {"id": 1, "info": "Alice | 30", "email": "alice@example.com"}
    user = User.model_validate(data)
    assert user.info.name == "Alice"
    assert user.info.age == 30


def test_model_validate_json_method() -> None:
    """Test the model_validate_json() convenience method."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int
        email: str

    json_str = '{"name": "Alice", "age": 30, "email": "alice@example.com"}'
    user = User.model_validate_json(json_str)
    assert user.name == "Alice"
    assert user.age == 30
    assert user.email == "alice@example.com"

    # Should be equivalent to model_validate
    user2 = User.model_validate(json_str)
    assert user.name == user2.name
    assert user.age == user2.age
    assert user.email == user2.email


def test_json_parsable_model_rejects_plain_text() -> None:
    """Test that ParsableModel rejects non-JSON strings."""

    class User(ParsableModel):
        parser = Json()
        name: str
        age: int

    # This should fail with ValidationError (not JSONDecodeError)
    with pytest.raises(ValidationError):
        User.model_validate("not a json string")

    # String that starts with '{' but isn't valid JSON should fail gracefully
    with pytest.raises(ValidationError):
        User.model_validate("{invalid json")


def test_json_pattern_non_string_input() -> None:
    """Test that Json.parse raises TypeError for non-string input."""
    pattern = Json()

    with pytest.raises(TypeError, match="Expected string"):
        pattern.parse(123)  # type: ignore[arg-type]


def test_json_pattern_non_object() -> None:
    """Test that Json.parse raises ValueError for non-object JSON."""
    pattern = Json()

    # JSON array (not an object)
    with pytest.raises(ValueError, match="JSON value must be an object"):
        pattern.parse("[1, 2, 3]")

    # JSON string (not an object)
    with pytest.raises(ValueError, match="JSON value must be an object"):
        pattern.parse('"just a string"')

    # JSON number (not an object)
    with pytest.raises(ValueError, match="JSON value must be an object"):
        pattern.parse("123")
