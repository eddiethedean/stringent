from typing import Annotated, Any, Self

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import Field, ValidationError, ValidationInfo, field_validator, model_validator

from stringent import Format, Json, ParsableModel, ParseResult, StringentError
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


def test_recovery_is_consistent_across_representations() -> None:
    class Row(ParsableModel):
        parser = Json() | Format("{name}:{id}")
        name: str
        id: int

    result = Row.try_validate({"name": "A", "id": "bad"})
    assert result == Row.try_validate('{"name":"A","id":"bad"}') == Row.try_validate("A:bad")
    assert result.partial == {"name": "A"}
    assert result.errors[0].input == "bad"
    assert not result.ok
    with pytest.raises(StringentError):
        result.unwrap()
    success = Row.try_validate("A:3")
    assert success.ok and success.value == Row(name="A", id=3)
    assert success.errors == () and success.partial == {}


class Guarded(ParsableModel):
    parser = Json() | Format("{name}:{count}")
    name: str
    count: int

    @model_validator(mode="before")
    @classmethod
    def check_raw(cls, value: Any) -> Any:
        if isinstance(value, str):
            if value.startswith("#"):
                raise ValueError("Comments forbidden")
            return value.removeprefix("new:")
        return value


@given(
    st.one_of(
        st.text(),
        st.integers().map(lambda i: f"new:A:{i}"),
        st.integers().map(lambda i: f"#blocked:{i}"),
        st.integers().map(lambda i: '{"name":"A","count":' + str(i) + "}"),
    ),
    st.booleans(),
)
@example("#blocked:7", False)
@example("new:A:7", False)
@example("A:bad", False)
def test_validation_equivalence(text: str, strict: bool) -> None:
    parsed = Guarded.try_validate(text, strict=strict)
    try:
        expected = Guarded.model_validate(text, strict=strict)
    except ValidationError as exc:
        assert not parsed.ok
        assert [e.type for e in parsed.errors] == [e["type"] for e in exc.errors()]
    else:
        assert parsed.ok
        assert expected == parsed.unwrap()


def test_recovery_is_scoped_to_root_and_preserves_raw_validation() -> None:
    assert Guarded.try_validate("#blocked:7").errors[0].type == "value_error"
    assert Guarded.model_validate("new:A:7").count == 7
    assert Guarded.try_validate("new:A:bad").partial == {"name": "A"}

    class Tree(ParsableModel):
        parser = Json() | Format("{name}")
        name: str
        child: "Tree | None" = None

    assert Tree.model_validate('{"name":"A","child":"B"}').child == Tree(name="B")
    failed = Tree.try_validate('{"name":"A","child":{"name":1}}')
    assert failed.partial == {"name": "A"}
    assert failed.errors[0].field == "child.name"


def test_recovery_survives_wrap_retry() -> None:
    class Retry(ParsableModel):
        parser = Format("name={name}")
        name: str

        @model_validator(mode="wrap")
        @classmethod
        def retry(cls, value: Any, handler: Any) -> Any:
            try:
                return handler(value)
            except ValidationError:
                if isinstance(value, str) and value.startswith("~"):
                    return handler(value[1:])
                raise

    assert Retry.model_validate("~name=Alice").name == "Alice"
    assert Retry.try_validate("~name=Alice").unwrap().name == "Alice"
    assert not Retry.try_validate("~invalid").ok
    assert Retry.model_validate("name=Alice").name == "Alice"


def test_reentrant_validation_does_not_overwrite_recovery() -> None:
    class Row(ParsableModel):
        parser = Format("item={n}") | Format("nested={n}") | Format("copy={n}")
        n: int

        @model_validator(mode="before")
        @classmethod
        def check(cls, value: Any) -> Any:
            if isinstance(value, str) and value.startswith("copy="):
                assert cls.model_validate("item=1").n == 1
                assert cls.try_validate("nested=2").unwrap().n == 2
            return value

    assert Row.model_validate("copy=3").n == 3
    assert Row.try_validate("copy=4").unwrap().n == 4
    assert Row.try_validate("copy=bad").errors[0].input == "bad"
