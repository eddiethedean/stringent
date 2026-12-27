from typing import Annotated, Self
from unittest.mock import patch

import formatparse
import pytest
from pydantic import ConfigDict, Field, ValidationError, model_validator

from stringent import Format, ParsableModel, ParseConfigError, ParseResult
from tests.sample_models import Info


def test_error_recovery() -> None:
    """Test error recovery mode."""

    class Record(ParsableModel):
        parser = Format("{name} | {age} | {city}")
        name: str
        age: int
        city: str

    # Recovery mode - returns partial result
    result = Record.try_parse("Alice | invalid | NYC")
    assert isinstance(result, ParseResult)
    assert result.partial == {"name": "Alice", "city": "NYC"}
    assert [error.field for error in result.errors] == ["age"]
    assert not result.ok

    # Raising API
    with pytest.raises(ValidationError):
        Record.parse("Alice | invalid | NYC")


@pytest.mark.parametrize("nested", ["Bob | invalid | NYC", {"name": "Bob", "age": "invalid"}])
def test_recovery_omits_failed_fields_without_mutating_input(nested: str | dict) -> None:
    class Entry(ParsableModel):
        name: str
        age: int = Field(alias="years")
        info: Annotated[Info, Format("{name} | {age} | {city}")]

    data = {"name": "Alice", "years": "invalid", "info": nested}
    result = Entry.try_validate(data)
    assert isinstance(result, ParseResult)
    assert result.partial == {"name": "Alice"}
    assert {"years", "info.age"} <= {error.field for error in result.errors}
    assert data == {"name": "Alice", "years": "invalid", "info": nested}
    if isinstance(nested, dict):
        assert nested["age"] == "invalid"


def test_recovery_omits_multiple_errors_in_model_pattern() -> None:
    class Entry(ParsableModel):
        id: int
        name: str
        age: int

    result = Entry.try_parse("x:Alice:y", parser=Format("{id}:{name}:{age}"))
    assert isinstance(result, ParseResult)
    assert result.partial == {"name": "Alice"}
    assert {error.field for error in result.errors} == {"id", "age"}


def test_recovery_with_field_name_errors_and_aliased_input() -> None:
    class Entry(ParsableModel):
        model_config = ConfigDict(loc_by_alias=False)
        age: int = Field(alias="years")
        name: str

    result = Entry.try_validate({"name": "Bob", "years": "invalid"})
    assert isinstance(result, ParseResult)
    assert result.partial == {"name": "Bob"}
    assert result.errors[0].field == "age"


def test_recovery_model_wide_error() -> None:
    class Interval(ParsableModel):
        start: int
        end: int

        @model_validator(mode="after")
        def validate_interval(self) -> Self:
            if self.start > self.end:
                raise ValueError("Reversed interval")
            return self

    result = Interval.try_validate({"start": 4, "end": 1})
    assert isinstance(result, ParseResult)
    assert result.partial == {}
    assert "Reversed interval" in result.errors[0].error


def test_model_pattern_reuse_across_parse_and_recovery() -> None:
    class Entry(ParsableModel):
        parser = Format("row={number}")
        number: int

    with patch.object(formatparse, "compile", wraps=formatparse.compile) as compile_pattern:
        assert Entry.parse("row=1").model_dump() == {"number": 1}
        assert Entry.parse("row=2").model_dump() == {"number": 2}
        assert isinstance(Entry.try_parse("row=bad"), ParseResult)
        assert Entry.try_parse("row=3", parser=Format("row={number}")).unwrap() == Entry(number=3)
        assert Entry.parse("item=4", parser=Format("item={number}")) == Entry(number=4)
        assert Entry.try_parse("item=5", parser=Format("item={number}")).unwrap() == Entry(number=5)
        assert compile_pattern.call_count == 1


def test_try_parse_no_pattern() -> None:
    """Test try_parse when no pattern is provided."""

    class ModelWithoutPattern(ParsableModel):
        """Model without parser defined."""

        name: str
        age: int

    with pytest.raises(ParseConfigError, match=r"Set ModelWithoutPattern\.parser"):
        ModelWithoutPattern.try_parse("test")


def test_try_parse_pattern_matching_failure() -> None:
    """Test try_parse when pattern matching fails."""

    class ModelWithPattern(ParsableModel):
        """Model with pattern."""

        parser = Format("{name} | {age}")

        name: str
        age: int

    # Use a string that doesn't match the pattern
    result = ModelWithPattern.try_parse("invalid format")

    assert isinstance(result, ParseResult)
    assert len(result.errors) > 0
    assert any(error.type == "parse_mismatch" for error in result.errors)


def test_try_validate_strict_mode() -> None:
    """Test try_validate in strict mode."""

    class TestModel(ParsableModel):
        """Test model."""

        name: str
        age: int

    result = TestModel.try_validate({"name": "Alice", "age": "3"}, strict=True)
    assert not result.ok
    assert result.errors[0].type == "int_type"


def test_try_validate_string_input() -> None:
    """Test try_validate with string input that fails validation."""

    class TestModel(ParsableModel):
        """Test model."""

        name: str
        age: int

    # String input that can't be parsed
    result = TestModel.try_validate("not a dict")

    assert isinstance(result, ParseResult)
    assert len(result.errors) > 0
    assert result.partial == {}  # Should be empty dict for string input
