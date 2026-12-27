"""Composable parsers and Pydantic Annotated metadata."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Never

import formatparse
from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import PydanticCustomError, core_schema

from stringent._cache import compile_format, compile_variation
from stringent._optional import possible_suffix, split_pattern, strip_input, variations
from stringent.errors import (
    ParseConfigError,
    ParseConversionError,
    ParseMismatch,
    PatternSyntaxError,
)


class Parser(ABC):
    """Subclass to extract named fields and use the parser in chains and Annotated."""

    __slots__ = ()

    @classmethod
    def register(cls, subclass: type) -> Never:
        # Virtual subclasses would lack composition and Pydantic hooks.
        raise TypeError(f"Inherit from {cls.__name__} instead of using virtual subclasses")

    @abstractmethod
    def parse(self, value: str) -> dict[str, Any]:
        """Return extracted fields or raise ParseMismatch."""

    def __or__(self, other: "Parser") -> "Parser":
        if not isinstance(other, Parser):
            return NotImplemented
        require_parser(self)
        require_parser(other)
        left = self.parsers if isinstance(self, _Chain) else (self,)
        right = other.parsers if isinstance(other, _Chain) else (other,)
        return _Chain(left + right)

    def __get_pydantic_core_schema__(
        self, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        require_parser(self)
        return core_schema.no_info_before_validator_function(
            lambda value: parse_input(self, value), handler(source_type)
        )

    def __get_pydantic_json_schema__(
        self, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        return input_schema(handler(schema), handler)


def require_parser(value: object) -> None:
    """Reject invalid parser definitions before processing any input."""
    if Parser not in type(value).__mro__:
        raise ParseConfigError("Expected a Parser instance")
    if not callable(getattr(value, "parse", None)):
        raise ParseConfigError("Parser.parse must be callable")


def extract(parser: Parser, value: str) -> dict[str, Any]:
    """Check the output of third-party parsers before handing it to Pydantic."""
    if not isinstance(value, str):
        raise TypeError(f"Expected string, got {type(value).__name__}")
    result = parser.parse(value)
    if not isinstance(result, dict):
        raise ParseConfigError("Parser.parse() must return a dictionary")
    return result


def parse_input(parser: Parser, value: Any) -> Any:
    """Translate extraction failures into field-local validation errors."""
    if not isinstance(value, str):
        return value
    try:
        return extract(parser, value)
    except ParseMismatch as exc:
        raise PydanticCustomError("parse_mismatch", "{message}", {"message": str(exc)}) from exc
    except ParseConversionError as exc:
        raise PydanticCustomError("parse_conversion", "{message}", {"message": str(exc)}) from exc


def input_schema(schema: JsonSchemaValue, handler: GetJsonSchemaHandler) -> JsonSchemaValue:
    if handler.mode == "serialization" or {"type": "string"} in schema.get("anyOf", []):
        return schema
    return {"anyOf": [schema, {"type": "string"}]}


@dataclass(frozen=True, slots=True)
class Format(Parser):
    """Match named format fields, including optional placeholders such as {city?}."""

    pattern: str
    _compiled: formatparse.FormatParser = field(init=False, repr=False, compare=False)
    _optional: frozenset[str] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        normalized, optional = split_pattern(self.pattern)
        object.__setattr__(self, "_compiled", compile_format(normalized))
        object.__setattr__(self, "_optional", frozenset(optional))

    def parse(self, value: str) -> dict[str, Any]:
        """Extract fields, trimming strings and omitting blank optional values."""
        if not isinstance(value, str):
            raise TypeError(f"Expected string, got {type(value).__name__}")
        text = strip_input(self.pattern, value) if self._optional else value.strip()
        try:
            result = self._compiled.parse(text)
            if result is None and self._optional and possible_suffix(self.pattern, text):
                for variation in variations(self.pattern, text):
                    result = compile_variation(variation).parse(text)
                    if result is not None:
                        break
        except PatternSyntaxError:
            raise
        except (ValueError, OverflowError) as exc:
            raise ParseConversionError(str(exc)) from exc
        if result is None:
            raise ParseMismatch(f"Input does not match pattern {self.pattern!r}")
        parsed = {k: v.strip() if isinstance(v, str) else v for k, v in result.named.items()}
        for name in self._optional:
            if parsed.get(name) == "":
                del parsed[name]
        return parsed


@dataclass(frozen=True, slots=True)
class _Chain(Parser):
    parsers: tuple[Parser, ...]

    def parse(self, value: str) -> dict[str, Any]:
        for parser in self.parsers:
            try:
                return extract(parser, value)
            except ParseMismatch:
                continue
        raise ParseMismatch("Input did not match any pattern")
