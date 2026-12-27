"""Composable parsers and Pydantic Annotated metadata."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeGuard, runtime_checkable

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


@runtime_checkable
class Parser(Protocol):
    """Extract named values from a string. Raise ParseMismatch to allow fallback."""

    def parse(self, value: str) -> dict[str, Any]: ...


def is_parser(obj: object) -> TypeGuard[Parser]:
    """A runtime protocol check alone also matches classes with unbound methods."""
    return not isinstance(obj, type) and isinstance(obj, Parser) and callable(obj.parse)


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


class Pattern(ABC):
    """Base for parsers supporting composition and native Pydantic metadata."""

    __slots__ = ()

    @abstractmethod
    def parse(self, value: str) -> dict[str, Any]:
        """Return extracted fields or raise ParseMismatch."""

    def __or__(self, other: Parser) -> "Chain":
        if is_parser(other):
            return Chain((self, other))
        return NotImplemented

    def __ror__(self, other: object) -> "Chain":
        if is_parser(other):
            return Chain((other, self))
        return NotImplemented

    def __get_pydantic_core_schema__(
        self, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        return core_schema.no_info_before_validator_function(
            lambda value: parse_input(self, value), handler(source_type)
        )

    def __get_pydantic_json_schema__(
        self, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        return input_schema(handler(schema), handler)


@dataclass(frozen=True, slots=True)
class Format(Pattern):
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


@dataclass(frozen=True, slots=True, init=False)
class Chain(Pattern):
    """Try parsers in order until one extracts a dictionary."""

    patterns: tuple[Parser, ...]

    def __init__(self, patterns: Sequence[Parser]) -> None:
        if not patterns:
            raise ParseConfigError("Chain requires at least one pattern")
        flat: list[Parser] = []
        for i, pattern in enumerate(patterns):
            if not is_parser(pattern):
                raise TypeError(f"All patterns must implement Parser, invalid index {i}")
            if isinstance(pattern, Chain):
                flat.extend(pattern.patterns)
            else:
                flat.append(pattern)
        object.__setattr__(self, "patterns", tuple(flat))

    def parse(self, value: str) -> dict[str, Any]:
        """Advance only on ParseMismatch. Validation happens after the chain."""
        for pattern in self.patterns:
            try:
                return extract(pattern, value)
            except ParseMismatch:
                continue
        raise ParseMismatch("Input did not match any pattern")
