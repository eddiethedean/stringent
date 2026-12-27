"""Contract checks shared by standalone parsers, chains and Pydantic."""

from typing import Annotated, Any

import pytest
from pydantic import TypeAdapter

from stringent import (
    Format,
    Json,
    ParsableModel,
    ParseConfigError,
    ParseMismatch,
    Parser,
    PatternSyntaxError,
    Regex,
)


class Tagged(Parser):
    def _parse(self, value: str) -> dict[str, str]:
        if not value.startswith("@"):
            raise ParseMismatch("Expected a leading @")
        return {"name": value[1:]}


@pytest.mark.parametrize(
    ("parser", "text"),
    [
        (Json(), '{"name":"Ada"}'),
        (Format("user={name}"), "user=Ada"),
        (Regex(r"@(?P<name>\w+)"), "@Ada"),
        (Tagged(), "@Ada"),
        (Json() | Tagged(), "@Ada"),
    ],
)
def test_parse_contract(parser: Parser, text: str) -> None:
    assert parser.parse(text) == {"name": "Ada"}
    with pytest.raises(ParseMismatch):
        parser.parse("unmatched")
    with pytest.raises(TypeError, match="Expected string"):
        parser.parse(42)  # type: ignore[arg-type]


def test_syntax_errors_are_configuration_errors() -> None:
    assert issubclass(PatternSyntaxError, ParseConfigError)
    assert not issubclass(PatternSyntaxError, ValueError)
    with pytest.raises(ParseConfigError):
        Format("{")
    with pytest.raises(ParseConfigError):
        Regex("(")


class LazyRegex(Parser):
    def _parse(self, value: str) -> dict[str, Any]:
        return Regex("no named groups").parse(value)


class InvalidResult(Parser):
    def _parse(self, value: str) -> dict[str, Any]:
        return []  # type: ignore[return-value]


@pytest.mark.parametrize(
    ("parser", "error"),
    [(LazyRegex(), PatternSyntaxError), (InvalidResult(), ParseConfigError)],
)
def test_configuration_errors_abort_all_fallback(parser: Parser, error: type[Exception]) -> None:
    configured = parser

    class Record(ParsableModel):
        parser = configured
        name: str

    with pytest.raises(error):
        parser.parse("Ada")
    with pytest.raises(error):
        (parser | Format("{name}")).parse("Ada")
    with pytest.raises(error):
        Record.model_validate("Ada")
    with pytest.raises(error):
        Record.try_validate("Ada")
    with pytest.raises(error):
        TypeAdapter(Annotated[dict[str, str], parser]).validate_python("Ada")
    with pytest.raises(error):
        TypeAdapter(Annotated[dict[str, str], parser] | str).validate_python("Ada")
    with pytest.raises(error):
        TypeAdapter(Record | str).validate_python("Ada")


def test_recursive_model_schema_exposes_text_only_on_input() -> None:
    class Node(ParsableModel):
        parser = Json()
        name: str
        child: "Node | None" = None

    schema = Node.model_json_schema()["$defs"]["Node"]
    assert {branch["type"] for branch in schema["anyOf"]} == {"object", "string"}
    output = Node.model_json_schema(mode="serialization")["$defs"]["Node"]
    assert output["type"] == "object"
    assert "anyOf" not in output
