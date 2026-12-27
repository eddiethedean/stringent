"""Regression cases for extraction and Pydantic error locations in 0.4.0."""

import sys
from typing import Annotated, Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from stringent import Format, Json, ParsableModel, ParseMismatch, Parser, PatternSyntaxError, Regex


@given(st.sampled_from(["|", "AT", "::", "{{"]), st.booleans(), st.booleans())
def test_blank_edge_equivalence(marker: str, leading: bool, typed: bool) -> None:
    field = "{id:d}" if typed else "{name}"
    value = "7" if typed else "Ada"
    literal = marker.lower().replace("{{", "{")
    if leading:
        pattern = "{first?} / {second?} " + marker + " " + field
        text = f" {literal} {value}"
    else:
        pattern = field + " " + marker + " {first?} / {second?}"
        text = f"{value} {literal} "
    expected = Format(field).parse(value)
    assert (Format(pattern) | Format("{raw}")).parse(text) == expected
    assert Format(pattern).parse(text.strip()) == expected


@pytest.mark.parametrize("by_alias", [True, False])
def test_wrap_restores_input_after_validation(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(populate_by_name=True, loc_by_alias=by_alias)
        name: str
        age: int = Field(alias="years")

        @model_validator(mode="wrap")
        @classmethod
        def rename(cls, data: Any, handler: Any) -> Any:
            data["years"] = data.pop("age")
            try:
                return handler(data)
            finally:
                data["age"] = data.pop("years")

    data = {"name": "Ada", "age": "bad"}
    assert Record.try_validate(data).partial == {"name": "Ada"}
    assert data == {"name": "Ada", "age": "bad"}


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("invalid", ["age", "years", "both"])
def test_typed_extra_colliding_with_field_name(by_alias: bool, invalid: str) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(extra="allow", loc_by_alias=by_alias)
        __pydantic_extra__: dict[str, int]
        age: int = Field(alias="years")

    data = {"age": 1, "years": 42, "other": 3}
    bad = {key: "bad" for key in ("age", "years") if invalid in (key, "both")}
    result = Record.try_validate({**data, **bad})
    assert result.partial == {k: v for k, v in data.items() if k not in bad}


class Cat(ParsableModel):
    parser = Format("cat={age}")
    age: int


class Dog(ParsableModel):
    parser = Format("dog={age}")
    age: int


class Owner(ParsableModel):
    pet: Cat | Dog


def test_union_locations_are_stable() -> None:
    data = {"pet": "cat=bad"}
    with pytest.raises(ValidationError) as caught:
        Owner.model_validate(data)
    paths = [e["loc"] for e in caught.value.errors()]
    assert paths == [("pet", "function-wrap[Cat()]", "age"), ("pet", "function-wrap[Dog()]")]
    assert [e.field for e in Owner.try_validate(data).errors] == [
        ".".join(map(str, p)) for p in paths
    ]


def test_oversized_regex_is_a_configuration_error() -> None:
    limit = sys.get_int_max_str_digits()
    if not limit:
        pytest.skip("integer digit limit disabled")
    pattern = "(?P<id>a{" + "9" * (limit + 1) + "})"

    class Lazy(Parser):
        def _parse(self, value: str) -> dict[str, Any]:
            return Regex(pattern).parse(value)

    with pytest.raises(PatternSyntaxError):
        Regex(pattern)
    with pytest.raises(PatternSyntaxError):
        TypeAdapter(Annotated[dict[str, str], Lazy()] | str).validate_python("a")


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_json_constants_are_mismatches(constant: str) -> None:
    class Record(ParsableModel):
        parser = Json()
        n: float

    text = '{"n":' + constant + "}"
    with pytest.raises(ParseMismatch):
        Json().parse(text)
    assert (Json() | Format("{raw}")).parse(text) == {"raw": text}
    with pytest.raises(ValidationError):
        Record.model_validate(text)
    assert Record.try_validate(text).errors[0].type == "parse_mismatch"
    assert Json().parse('{"n":"' + constant + '"}') == {"n": constant}


@pytest.mark.parametrize("by_alias", [True, False])
def test_validator_moves_extra_over_existing_alias(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(populate_by_name=True, loc_by_alias=by_alias, extra="allow")
        age: int = Field(alias="years")

        @model_validator(mode="before")
        @classmethod
        def rename(cls, data: Any) -> Any:
            data["years"] = data.pop("age")
            return data

    result = Record.try_validate({"years": 3, "age": "invalid", "other": 7})
    assert result.partial == {"other": 7}


def test_nested_typed_extra_collision() -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(extra="allow", loc_by_alias=False)
        __pydantic_extra__: dict[str, list[int]]
        scores: list[int] = Field(alias="points")

    result = Record.try_validate({"scores": ["bad"], "points": [42]})
    assert result.partial == {"points": [42]}
    assert result.errors[0].field == "scores.0"
