from collections import defaultdict
from typing import Annotated, Any, Self
from unittest.mock import patch

import formatparse
import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import (
    AliasChoices,
    AliasPath,
    ConfigDict,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

from stringent import Format, Json, ParsableModel, ParseResult
from tests.sample_models import Info


def test_error_recovery() -> None:
    """Test error recovery mode."""

    class Record(ParsableModel):
        parser = Format("{name} | {age} | {city}")
        name: str
        age: int
        city: str

    # Recovery mode - returns partial result
    result = Record.try_validate("Alice | invalid | NYC")
    assert isinstance(result, ParseResult)
    assert result.partial == {"name": "Alice", "city": "NYC"}
    assert [error.field for error in result.errors] == ["age"]
    assert not result.ok

    # Raising API
    with pytest.raises(ValidationError):
        Record.model_validate("Alice | invalid | NYC")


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
        parser = Format("{id}:{name}:{age}")
        id: int
        name: str
        age: int

    result = Entry.try_validate("x:Alice:y")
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
        assert Entry.model_validate("row=1").model_dump() == {"number": 1}
        assert Entry.model_validate("row=2").model_dump() == {"number": 2}
        assert isinstance(Entry.try_validate("row=bad"), ParseResult)
        assert Entry.try_validate("row=3").unwrap() == Entry(number=3)
        assert compile_pattern.call_count == 0


def test_try_validate_pattern_matching_failure() -> None:
    """Test try_validate when pattern matching fails."""

    class ModelWithPattern(ParsableModel):
        """Model with pattern."""

        parser = Format("{name} | {age}")

        name: str
        age: int

    # Use a string that doesn't match the pattern
    result = ModelWithPattern.try_validate("invalid format")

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


@pytest.mark.parametrize("data", ["Alice | 42", "Alice | bad", "unmatched"])
def test_validation_success_is_explicit(data: str) -> None:
    class Record(ParsableModel):
        parser = Format("{name} | {age}")
        name: str
        age: int

    result = Record.try_validate(data)
    assert result.ok == (data == "Alice | 42")
    with pytest.raises(TypeError, match=r"result\.ok"):
        bool(result)


@pytest.mark.parametrize("in_place", [True, False])
def test_recovery_captures_mapping_before_model_validators(in_place: bool) -> None:
    class Entry(ParsableModel):
        name: str
        age: int
        added: str

        @model_validator(mode="before")
        @classmethod
        def normalize(cls, data: dict[str, str]) -> dict[str, str]:
            target = data if in_place else data.copy()
            target.update(name="rewritten", added="synthetic")
            return target

    result = Entry.try_validate({"name": "original", "age": "bad"})
    assert result.errors[0].field == "age"
    assert result.partial == {"name": "original"}


def test_recovery_snapshots_non_dict_mapping_and_preserves_text_extraction() -> None:
    from collections import UserDict

    class Entry(ParsableModel):
        parser = Format("{name}:{age}")
        name: str
        age: int

        @model_validator(mode="before")
        @classmethod
        def normalize(cls, data: object) -> object:
            if isinstance(data, UserDict):
                return {"name": "rewritten", "age": data["age"]}
            return data

    assert Entry.try_validate(UserDict(name="original", age="bad")).partial == {"name": "original"}
    assert Entry.try_validate("extracted:bad").partial == {"name": "extracted"}


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("age", [{}, {"age": "bad"}])
def test_shared_alias_paths_exclude_failed_parent_only(by_alias: bool, age: dict[str, str]) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        name: str = Field(validation_alias=AliasPath("payload", "name"))
        age: int = Field(validation_alias=AliasPath("payload", "age"))
        label: str = Field(alias="age")

    result = Record.try_validate({"payload": {"name": "Ada", **age}, "age": "group"})
    assert result.partial == {"age": "group"}
    assert result.errors[0].field == ("payload.age" if by_alias else "age")
    assert result.errors[0].type == ("int_parsing" if age else "missing")


@pytest.mark.parametrize("by_alias", [True, False])
def test_missing_alias_choice_excludes_incomplete_path(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        name: str = Field(validation_alias=AliasPath("payload", "name"))
        age: int = Field(validation_alias=AliasChoices("years", AliasPath("payload", "age")))
        key: str

    data = {"payload": {"name": "Ada"}, "key": "ok"}
    assert Record.try_validate(data).partial == {"key": "ok"}
    # A supplied higher-priority alias leaves the other input unaffected.
    assert Record.try_validate({**data, "years": "bad"}).partial == data


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("in_place", [True, False])
def test_before_validator_moves_invalid_input_to_alias(by_alias: bool, in_place: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias, populate_by_name=True)
        name: str
        age: int = Field(alias="years")

        @model_validator(mode="before")
        @classmethod
        def normalize(cls, data: dict[str, str]) -> dict[str, str]:
            target = data if in_place else data.copy()
            target["years"] = target.pop("age")
            return target

    result = Record.try_validate({"name": "Ada", "age": "bad"})
    assert result.errors[0].field == ("years" if by_alias else "age")
    assert result.partial == {"name": "Ada"}


class ByAlias(ParsableModel):
    parser = Json()
    key: str
    name: str = Field(validation_alias=AliasPath("payload", "name"))
    age: int = Field(validation_alias=AliasChoices("years", AliasPath("payload", "age")))


class ByName(ByAlias):
    model_config = ConfigDict(loc_by_alias=False)


@given(
    st.fixed_dictionaries(
        {"key": st.just("original")},
        optional={
            "payload": st.fixed_dictionaries(
                {},
                optional={
                    "name": st.one_of(st.just("Ada"), st.none()),
                    "age": st.one_of(st.just("bad"), st.integers(0, 100)),
                },
            ),
            "years": st.one_of(st.just("bad"), st.integers(0, 100)),
        },
    )
)
def test_recovery_equivalence_across_diagnostic_locations(data: dict[str, Any]) -> None:
    import json

    aliased = ByAlias.try_validate(data)
    named = ByName.try_validate(data)
    assert aliased.partial == named.partial
    assert [e.type for e in aliased.errors] == [e.type for e in named.errors]
    text = json.dumps(data)
    assert ByAlias.try_validate(text) == aliased
    assert ByName.try_validate(text) == named


def test_recovery_isolates_reentrant_calls_and_preserves_context_identity() -> None:
    context = object()

    class Row(ParsableModel):
        parser = Format("{name}:{age}")
        name: str
        age: int

        @field_validator("name")
        @classmethod
        def check(cls, name: str, info: ValidationInfo) -> str:
            if name == "outer":
                assert info.context is context
                assert cls.try_validate("inner:bad").partial == {"name": "inner"}
                assert cls.model_validate("valid:1").age == 1
                assert cls.try_validate({"name": "nested", "age": "bad"}).partial == {
                    "name": "nested"
                }
            return name

    for data in ("outer:bad", {"name": "outer", "age": "bad"}):
        result = Row.try_validate(data, context=context)
        assert result.partial == {"name": "outer"}
        assert result.errors[0].field == "age"


def test_retry_captures_last_extracted_mapping_on_failure() -> None:
    class Row(ParsableModel):
        parser = Format("{name}:{age}")
        name: str
        age: int

        @model_validator(mode="wrap")
        @classmethod
        def retry(cls, data: Any, handler: Any) -> Any:
            try:
                return handler(data)
            except ValidationError:
                return handler("second:invalid")

    result = Row.try_validate("first:bad")
    assert result.partial == {"name": "second"}
    assert result.errors[0].input == "invalid"


def test_recovery_does_not_create_missing_mapping_entries() -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(populate_by_name=True)
        name: str
        age: int = Field(alias="years")

    data: defaultdict[str, str] = defaultdict(str, name="Ada")
    result = Record.try_validate(data)
    assert data == {"name": "Ada"}
    assert result.partial == {"name": "Ada"}
    assert result.errors[0].type == "missing"


def test_alias_path_does_not_index_into_text() -> None:
    class Record(ParsableModel):
        age: int = Field(validation_alias=AliasChoices(AliasPath("values", 0), "age"))
        name: str

    result = Record.try_validate({"values": "42", "age": "bad", "name": "Ada"})
    assert result.partial == {"name": "Ada"}
    assert result.errors[0].field == "age"
