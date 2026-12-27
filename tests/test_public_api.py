from dataclasses import FrozenInstanceError
from typing import Any, ClassVar

import pytest

import stringent
from stringent import (
    Format,
    Json,
    ParsableModel,
    ParseConfigError,
    Parser,
    PatternSyntaxError,
    Regex,
)
from tests.sample_models import Item


def test_parser_definitions_and_class_constants() -> None:
    class Record(ParsableModel):
        CODE: ClassVar[Parser] = Format("{code}")

    assert Record.CODE.parse("x") == {"code": "x"}
    chain = Json() | Record.CODE
    assert not hasattr(Json(), "__dict__")
    for parser in (Record.CODE, chain, Regex("(?P<code>.+)")):
        assert isinstance(parser, Parser)
        with pytest.raises(FrozenInstanceError):
            setattr(parser, "parsers" if parser is chain else "pattern", None)


def test_parser_syntax_and_configuration_errors() -> None:
    with pytest.raises(PatternSyntaxError):
        Format("{")
    with pytest.raises(PatternSyntaxError):
        Regex("no named groups")
    with pytest.raises(ParseConfigError):

        class Invalid(ParsableModel):
            parser = "id={id}"  # type: ignore[assignment]


def test_removed_surface() -> None:
    for name in (
        "parse",
        "parse_json",
        "RegexParsePattern",
        "JsonParsePattern",
        "parse_regex",
        "ParseConfig",
        "Chain",
        "Pattern",
        "ParseErrorDetail",
        "ChainedParsePattern",
        "JsonParsableModel",
        "ParsePattern",
    ):
        assert not hasattr(stringent, name)
    for name in (
        "parse",
        "try_parse",
        "parse_with_recovery",
        "model_validate_with_recovery",
        "parse_json",
        "from_json",
    ):
        assert not hasattr(Item, name)


def test_parser_defaults_are_rejected_without_removing_constants() -> None:
    with pytest.raises(ParseConfigError, match="Annotated"):

        class InvalidDefault(ParsableModel):
            item: Item = Format("{id}")  # type: ignore[assignment]


def test_model_validation_rejects_per_call_parsers() -> None:
    options: dict[str, Any] = {"parser": Format("id={id}")}
    for method in (Item.model_validate, Item.try_validate):
        with pytest.raises(TypeError, match="parser"):
            method("id=4", **options)
