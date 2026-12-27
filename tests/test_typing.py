"""Consumer checks run under pytest, mypy, Pyright and against the wheel."""

from importlib.util import find_spec
from typing import Annotated, Any, assert_type

from pydantic import BaseModel, TypeAdapter

import stringent
from stringent import Format, Json, Parser, Regex


class Entry(BaseModel):
    number: int


class ChildEntry(Entry):
    pass


class Payload(BaseModel):
    number: int


Parsed = Annotated[Payload, Format("n={number}") | Json()]


def test_validation_preserves_subclass() -> None:
    child = TypeAdapter(Annotated[ChildEntry, Json() | Format("{number}")])
    for entry in (
        assert_type(child.validate_python("7"), ChildEntry),
        assert_type(child.validate_python('{"number": 7}'), ChildEntry),
        assert_type(child.validate_json('{"number":7}'), ChildEntry),
        assert_type(child.validate_python({"number": 7}), ChildEntry),
    ):
        assert type(entry) is ChildEntry
        assert entry.number == 7


def test_no_recovery_api_in_distribution() -> None:
    assert not hasattr(ChildEntry, "try_validate")
    for name in ("ParseError", "ParseResult"):
        assert name not in stringent.__all__
        assert not hasattr(stringent, name)
    for module in ("stringent.results", "stringent.recovery", "stringent.models"):
        assert find_spec(module) is None


def test_annotated_and_parser_composition() -> None:
    adapter: TypeAdapter[list[Parsed]] = TypeAdapter(list[Parsed])
    values = assert_type(adapter.validate_python(["n=4", '{"number": 5}']), list[Payload])
    assert [p.number for p in values] == [4, 5]
    parser: Parser = Regex(r"n=(?P<number>\d+)")
    combined = assert_type(Json() | parser, Parser)
    assert Entry.model_validate(combined.parse("n=3")).number == 3


class Length(Parser):
    def _parse(self, value: str) -> dict[str, int]:
        return {"number": len(value)}


def test_custom_parser_types() -> None:
    parser = Length()
    assert assert_type(parser.parse("abc"), dict[str, Any]) == {"number": 3}
    chain = assert_type(Json() | parser, Parser)
    adapter: TypeAdapter[Payload] = TypeAdapter(Annotated[Payload, chain])
    assert assert_type(adapter.validate_python("abc"), Payload).number == 3
