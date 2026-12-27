"""Regression tests for optional patterns, alias recovery and schema generation."""

from typing import Annotated, assert_type

import pytest
from pydantic import AliasChoices, AliasPath, BaseModel, ConfigDict, Field, TypeAdapter

from stringent import Format, ParsableModel, ParseResult
from stringent._optional import variations


def test_recovery_result_as_pydantic_field() -> None:
    class InfoResult(BaseModel):
        name: str

    class Response(BaseModel):
        result: ParseResult[InfoResult]

    TypeAdapter(ParseResult[InfoResult]).json_schema()
    payload: dict[str, object] = {
        "value": None,
        "partial": {},
        "errors": [{"field": "pattern", "type": "pattern_error", "error": "bad", "input": None}],
    }
    response = Response.model_validate({"result": payload})
    assert response.model_dump(mode="json")["result"] == payload


@pytest.mark.parametrize("padding", ["", " ", "   "])
def test_blank_edge_fields(padding: str) -> None:
    assert Format("{name} | {age?}").parse(f"Bob |{padding}") == {"name": "Bob"}
    assert Format("{age?} | {name}").parse(f"{padding}| Bob") == {"name": "Bob"}


def test_blank_trailing_fields() -> None:
    assert Format("{name}, {age?}").parse("Bob,") == {"name": "Bob"}
    assert Format("{name} | {age?} | {city?}").parse("Bob | 42 |") == {"name": "Bob", "age": "42"}


def test_repeated_fields_constrain_which_optional_can_be_omitted() -> None:
    pattern = Format("{id}|{middle?}|{id}|{tail?}")
    assert pattern.parse("a|a|b") == {"id": "a", "tail": "b"}
    assert pattern.parse("a|b|a") == {"id": "a", "middle": "b"}


def test_distinct_delimiters_yield_first_fallback_lazily() -> None:
    import tracemalloc

    fields = [f":{i}={{x{i}?}}" for i in range(14)]
    pattern = "{id}" + "".join(fields) + "|{last:d}"
    value = "A" + "".join(f":{i}=a" for i in range(14)) + "|Z"
    tracing = tracemalloc.is_tracing()
    if not tracing:
        tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        candidates = variations(pattern, value)
        assert next(candidates) == pattern.replace(fields[-1], "").replace("?", "")
        assert tracemalloc.get_traced_memory()[0] - before < 1_000_000
    finally:
        if not tracing:
            tracemalloc.stop()


@pytest.mark.parametrize("by_alias", [False, True])
def test_recovery_excludes_alias_choices_and_paths(by_alias: bool) -> None:
    class Person(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        age: int = Field(validation_alias=AliasChoices("years", AliasPath("details", "years")))
        code: int = Field(validation_alias=AliasPath("codes", 0))
        name: str

    for age in ({"years": "bad"}, {"details": {"years": "bad"}}):
        data = {"name": "Bob", "codes": ["bad"], **age}
        result = Person.try_validate(data)
        assert isinstance(result, ParseResult)
        assert result.partial == {"name": "Bob"}
        assert len(result.errors) == 2


def test_typed_pattern_field() -> None:
    class Info(BaseModel):
        age: int

    class Record(ParsableModel):
        info: Annotated[Info, Format("age={age}") | Format("{age}")]

    record = Record.model_validate({"info": "age=30"})
    assert assert_type(record.info, Info).age == 30
    assert Record.model_validate({"info": {"age": 30}}) == record
