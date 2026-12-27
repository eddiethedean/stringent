from copy import copy

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from stringent import Format, ParsableModel, ParseError, ParseResult, StringentError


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
