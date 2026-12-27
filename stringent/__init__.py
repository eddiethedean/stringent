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
from stringent.format import Format
from stringent.json import Json
from stringent.models import ParsableModel
from stringent.parser import Parser
from stringent.regex import Regex

__all__ = [
    "Format",
    "Json",
    "ParsableModel",
    "ParseConfigError",
    "ParseConversionError",
    "ParseLimitError",
    "ParseMismatch",
    "Parser",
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
