from dataclasses import FrozenInstanceError
from typing import ClassVar

import pytest
from pydantic import BaseModel, ValidationError

import stringent
from stringent import (
    Format,
    Json,
    Parser,
    PatternSyntaxError,
    Regex,
)
from tests.sample_models import Item


def test_parser_definitions_and_class_constants() -> None:
    class Record(BaseModel):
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


def test_no_model_integration_shim() -> None:
    from importlib.util import find_spec

    assert "ParsableModel" not in stringent.__all__
    assert not hasattr(stringent, "ParsableModel")
    assert find_spec("stringent.models") is None
    with pytest.raises(ValidationError):
        Item.model_validate("id=4")
    assert Item.model_validate({"id": 4}).id == 4
