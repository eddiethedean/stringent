"""Consumer checks run under pytest, mypy, Pyright and against the wheel."""

from typing import Annotated, Any, assert_type

from pydantic import BaseModel, TypeAdapter

from stringent import Format, Json, ParsableModel, ParseError, Parser, ParseResult, Regex


class Entry(ParsableModel):
    parser = Json() | Format("{number}")
    number: int


class ChildEntry(Entry):
    pass


class Payload(BaseModel):
    number: int


Parsed = Annotated[Payload, Format("n={number}") | Json()]


def test_validation_preserves_subclass() -> None:
    assert isinstance(Entry.parser, Parser)
    for entry in (
        assert_type(ChildEntry.model_validate("7"), ChildEntry),
        assert_type(ChildEntry.model_validate('{"number": 7}'), ChildEntry),
        assert_type(ChildEntry.try_validate("7").unwrap(), ChildEntry),
        assert_type(ChildEntry.try_validate({"number": 7}).unwrap(), ChildEntry),
    ):
        assert type(entry) is ChildEntry
        assert entry.number == 7


def test_recovery_types() -> None:
    result = assert_type(Entry.try_validate("bad"), ParseResult[Entry])
    assert not result.ok
    assert assert_type(result.value, Entry | None) is None
    detail = assert_type(result.errors[0], ParseError)
    assert assert_type(detail.field, str) == "number"
    assert assert_type(detail.input, object) == "bad"
    success = assert_type(ChildEntry.try_validate("7"), ParseResult[ChildEntry])
    if success.ok:
        assert assert_type(success.unwrap(), ChildEntry).number == 7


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
