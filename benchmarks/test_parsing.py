"""Measure complete parsing calls, including expected failures."""

from typing import Annotated

import pytest
from pydantic import AliasPath, BaseModel, Field, TypeAdapter, ValidationError

from stringent import Format, ParseMismatch, Parser


class Entry(BaseModel):
    id: int
    city: str


def test_model(benchmark):
    validate = TypeAdapter(Annotated[Entry, Format("{id:d} | {city}")]).validate_python
    assert benchmark(validate, "7 | Rome") == Entry(id=7, city="Rome")


@pytest.mark.parametrize("count", [6, 10, 20])
def test_malformed_suffix(benchmark, count):
    pattern = Format("{id}" + "".join(f":{i}={{x{i}?}}" for i in range(count)) + "|{last:d}")
    value = "A" + "".join(f":{i}=a" for i in range(count)) + "|Z"

    def reject():
        with pytest.raises(ParseMismatch):
            pattern.parse(value)

    benchmark(reject)


def test_optional(benchmark):
    pattern = Format("{name} | {age?} | {city}")
    assert benchmark(pattern.parse, "Ada | Rome") == {"name": "Ada", "city": "Rome"}


@pytest.mark.parametrize("size", [32, 256, 1024, 4096])
def test_trailing_text(benchmark, size):
    parser = Format("{name} | {message}")
    message = ("some text " * (size // 10 + 1))[: size - 1] + "x"
    assert benchmark(parser.parse, f"Ada | {message}") == {"name": "Ada", "message": message}


def test_integer_mismatch(benchmark):
    parser = Format("{id:d} | {city}")

    def reject():
        try:
            parser.parse("bad-42 | Rome")
        except ParseMismatch:
            return
        raise AssertionError("Expected a mismatched integer")

    benchmark(reject)


class Tagged(Parser):
    def _parse(self, value: str) -> dict[str, str]:
        if not value.startswith("@"):
            raise ParseMismatch("Expected a leading @")
        return {"name": value[1:]}


def test_custom_parser(benchmark):
    assert benchmark(Tagged().parse, "@Ada") == {"name": "Ada"}


def test_optional_overflow_fallback(benchmark):
    parser = Format("prefix {name}|{tag?}|{id:d}") | Format("{text}")
    text = "x|9223372036854775808"
    assert benchmark(parser.parse, text) == {"text": text}


class Aliased(BaseModel):
    city: str
    id: int = Field(validation_alias=AliasPath("payload", "id"))


def test_nested_validation_error(benchmark):
    data = {"city": "Rome", "payload": {"id": "invalid"}}

    def reject():
        try:
            Aliased.model_validate(data)
        except ValidationError as exc:
            return exc.errors()[0]["loc"]
        raise AssertionError("Expected a validation error")

    assert benchmark(reject) == ("payload", "id")
