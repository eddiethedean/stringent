"""Composable string parsers for Pydantic models and Annotated types."""

from importlib.metadata import PackageNotFoundError, version

from stringent.errors import (
    ParseConfigError,
    ParseConversionError,
    ParseLimitError,
    ParseMismatch,
    PatternSyntaxError,
    StringentError,
)
from stringent.json import Json
from stringent.models import ParsableModel
from stringent.patterns import Chain, Format, Parser, Pattern
from stringent.recovery import ParseError, ParseResult
from stringent.regex import Regex

__all__ = [
    "Chain",
    "Format",
    "Json",
    "ParsableModel",
    "ParseConfigError",
    "ParseConversionError",
    "ParseError",
    "ParseLimitError",
    "ParseMismatch",
    "ParseResult",
    "Parser",
    "Pattern",
    "PatternSyntaxError",
    "Regex",
    "StringentError",
]

try:
    __version__ = version("stringent")
except PackageNotFoundError:
    import tomllib
    from pathlib import Path

    with (Path(__file__).parents[1] / "pyproject.toml").open("rb") as metadata:
        __version__ = tomllib.load(metadata)["project"]["version"]
