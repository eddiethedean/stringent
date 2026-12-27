"""Regression and equivalence checks for the 0.4.0 review."""

import sys
from copy import copy
from typing import Any
from unittest.mock import patch

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from stringent import (
    Format,
    Json,
    ParsableModel,
    ParseConversionError,
    ParseError,
    ParseLimitError,
    ParseMismatch,
    ParseResult,
    StringentError,
)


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
    parsed = Guarded.try_parse(text, strict=strict)
    validated = Guarded.try_validate(text, strict=strict)
    assert parsed == validated
    try:
        expected = Guarded.model_validate(text, strict=strict)
    except ValidationError as exc:
        assert not parsed.ok
        assert parsed.errors[0].type == exc.errors()[0]["type"]
        with pytest.raises((ValidationError, ParseMismatch, ParseConversionError)):
            Guarded.parse(text, strict=strict)
    else:
        assert parsed.ok
        assert expected == parsed.unwrap() == Guarded.parse(text, strict=strict)


def test_override_is_scoped_to_root_and_preserves_raw_validation() -> None:
    parser = Format("{name}={count}")
    assert Guarded.try_parse("#blocked=7", parser=parser).errors[0].type == "value_error"
    assert Guarded.parse("new:A=7", parser=parser).count == 7
    assert Guarded.try_parse("new:A=bad", parser=parser).partial == {"name": "A"}

    class Tree(ParsableModel):
        parser = Format("{name}")
        name: str
        child: "Tree | None" = None

    assert Tree.parse('{"name":"A","child":"B"}', parser=Json()).child == Tree(name="B")


@given(
    st.sampled_from([" ", "\t", ", ", " | ", "::", " / "]),
    st.sampled_from([" ", "\t", "\n", "  "]),
    st.integers(0, 999),
    st.sampled_from(["first", "middle", "last"]),
)
@example(" ", "\t", 31, "middle")
def test_optional_layout_equivalence(
    separator: str, whitespace: str, age: int, position: str
) -> None:
    fields = ["{name}", "{age:d}"]
    explicit = Format(separator.join(fields))
    fields.insert({"first": 0, "middle": 1, "last": 2}[position], "{title?}")
    optional = Format(separator.join(fields))
    actual = separator.replace("\t", " ").replace(" ", whitespace)
    text = f"Ada{actual}{age}"
    try:
        expected = explicit.parse(text)
    except ParseMismatch:
        with pytest.raises(ParseMismatch):
            optional.parse(text)
    else:
        assert optional.parse(text) == expected


def test_whitespace_does_not_select_a_broader_parser() -> None:
    parser = Format("{name} {title?} {age:d}") | Format("{name}")
    assert parser.parse("Ada\t31") == {"name": "Ada", "age": 31}


def test_backend_conversion_errors_stop_fallback() -> None:
    class Event(ParsableModel):
        parser = Format("{date:ti}") | Format("{date}")
        date: Any

    with pytest.raises(ParseConversionError):
        Event.parse("2024-02-31")
    with pytest.raises(ParseConversionError):
        (Format("{date:ti}") | Format("{date}")).parse("2024-02-31")
    for recover in (Event.try_parse, Event.try_validate):
        assert recover("2024-02-31").errors[0].type == "parse_conversion"


def test_json_limits_are_recoverable() -> None:
    if limit := sys.get_int_max_str_digits():
        oversized = '{"count":' + "9" * (limit + 1) + "}"
        with pytest.raises(ParseConversionError):
            Json().parse(oversized)
        assert Guarded.try_validate(oversized).errors[0].type == "parse_conversion"
    # The C decoder's nesting threshold varies by Python version and platform.
    with patch("stringent.json.json.loads", side_effect=RecursionError):
        with pytest.raises(ParseLimitError):
            Json().parse("{}")
        assert Guarded.try_parse("{}").errors[0].type == "parse_limit"


def test_recovery_distinguishes_invalid_and_string_keys() -> None:
    class Row(ParsableModel):
        model_config = ConfigDict(extra="allow")
        id: int

    result = Row.try_validate({"id": 1, 7: "invalid", "7": "valid"})
    assert result.partial == {"id": 1, "7": "valid"}
    assert result.errors[0].type == "invalid_key"


def test_extra_input_does_not_discard_valid_alias() -> None:
    class Row(ParsableModel):
        model_config = ConfigDict(extra="forbid", loc_by_alias=False)
        age: int = Field(alias="years")

    result = Row.try_validate({"years": 30, "age": "invalid"})
    assert result.errors[0].type == "extra_forbidden"
    assert result.partial == {"years": 30}


def test_result_invariants_and_serialization() -> None:
    adapter = TypeAdapter(ParseResult[int])
    error = ParseError("age", "invalid", "bad", None)
    with pytest.raises(ValueError):
        ParseResult[int](None, {}, ())
    with pytest.raises(ValueError):
        ParseResult(1, {}, (error,))
    with pytest.raises(ValueError):
        ParseResult(1, {"age": 2}, ())
    with pytest.raises(ValidationError):
        adapter.validate_python({"value": None, "partial": {}, "errors": []})
    source = {"name": "Ada"}
    result = ParseResult[int](None, source, (error,))
    source.clear()
    assert result.partial == {"name": "Ada"}
    with pytest.raises(TypeError):
        result.partial["name"] = "mutated"  # type: ignore[index]
    with pytest.raises(StringentError):
        result.unwrap()
    for item in (result, ParseResult(0, {}, ())):
        assert adapter.validate_json(adapter.dump_json(item)) == item


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("bad_key", ["unknown", 7])
def test_nested_key_errors_exclude_owning_input(by_alias: bool, bad_key: str | int) -> None:
    class Child(BaseModel):
        model_config = ConfigDict(extra="forbid")
        n: int

    class Parent(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        name: str
        child: Child = Field(alias="payload")

    result = Parent.try_validate({"name": "ok", "payload": {"n": 1, bad_key: 2}})
    assert result.partial == {"name": "ok"}
    assert result.errors[0].field == f"{'payload' if by_alias else 'child'}.{bad_key}"
    assert result.errors[0].type == ("invalid_key" if bad_key == 7 else "extra_forbidden")


def test_override_survives_wrap_retry() -> None:
    class Retry(ParsableModel):
        parser = Format("{name}")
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

    parser = Format("name={name}")
    assert Retry.parse("~name=Alice", parser=parser).name == "Alice"
    assert Retry.try_parse("~name=Alice", parser=parser).unwrap().name == "Alice"
    assert not Retry.try_parse("~invalid", parser=parser).ok
    assert Retry.model_validate("name=Alice").name == "name=Alice"


def test_reentrant_validation_does_not_inherit_or_consume_override() -> None:
    class Row(ParsableModel):
        parser = Format("item={n}")
        n: int

        @model_validator(mode="before")
        @classmethod
        def check(cls, value: Any) -> Any:
            if isinstance(value, str) and value.startswith("copy="):
                assert cls.model_validate("item=1").n == 1
                assert cls.try_parse("nested=2", parser=Format("nested={n}")).unwrap().n == 2
            return value

    override = Format("copy={n}")
    assert Row.parse("copy=3", parser=override).n == 3
    assert Row.try_parse("copy=4", parser=override).unwrap().n == 4


@given(
    st.sampled_from(["|", ",", "::", "/"]),
    st.sampled_from(["", " ", "\t", "\n"]),
    st.sampled_from([" ", "  ", "\t", "\n", "\t  "]),
)
@example("|", " ", "\t")
def test_blank_leading_field_equivalence(marker: str, padding: str, whitespace: str) -> None:
    parser = Format("{age?} " + marker + " {name}")
    text = padding + marker + whitespace + "Bob"
    assert parser.parse(text) == Format("{name}").parse("Bob")


def test_result_copy_and_pydantic_defaults() -> None:
    class Record(ParsableModel):
        values: list[int]
        n: int

    default = Record.try_validate({"values": [1], "n": 2})

    class Envelope(BaseModel):
        result: ParseResult[Record] = default

    first, second = Envelope(), Envelope()
    first.result.unwrap().values.append(3)
    assert second.result.unwrap().values == [1]
    assert default.unwrap().values == [1]

    failed = Record.try_validate({"values": [1], "n": "bad"})
    original = Envelope(result=failed)
    cloned = original.model_copy(deep=True)
    assert cloned == original
    cloned.result.partial["values"].append(2)
    assert original.result.partial["values"] == [1]
    with pytest.raises(TypeError):
        cloned.result.partial["values"] = []  # type: ignore[index]
    assert copy(failed) == failed
