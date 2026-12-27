"""The extraction contract shared by individual parsers and chains."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Never, final

from pydantic import GetCoreSchemaHandler
from pydantic_core import core_schema

from stringent._pydantic import parser_schema
from stringent.errors import ParseConfigError, ParseMismatch


class Parser(ABC):
    """Implement `_parse` to extract named fields for direct calls, chains and Annotated."""

    __slots__ = ()

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if cls.parse is not Parser.parse:
            raise ParseConfigError("Parser.parse is final. Implement _parse instead")
        if not callable(cls._parse):
            raise ParseConfigError("Parser._parse must be callable")

    @classmethod
    def register(cls, subclass: type) -> Never:
        # Virtual subclasses would lack composition and Pydantic hooks.
        raise TypeError(f"Inherit from {cls.__name__} instead of using virtual subclasses")

    @final
    def parse(self, value: str) -> dict[str, Any]:
        """Extract a dictionary from a string. Only ParseMismatch permits fallback."""
        if not isinstance(value, str):
            raise TypeError(f"Expected string, got {type(value).__name__}")
        result = self._parse(value)
        if not isinstance(result, dict):
            raise ParseConfigError("Parser._parse() must return a dictionary")
        return result

    @abstractmethod
    def _parse(self, value: str) -> dict[str, Any]:
        """Return extracted fields or raise ParseMismatch if the input does not match."""

    def __or__(self, other: "Parser") -> "Parser":
        if not isinstance(other, Parser):
            return NotImplemented
        return _Chain._combine(self, other)

    def __get_pydantic_core_schema__(
        self, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        return parser_schema(self, source_type, handler)


@dataclass(frozen=True, slots=True)
class _Chain(Parser):
    parsers: tuple[Parser, ...]

    @classmethod
    def _combine(cls, left: Parser, right: Parser) -> "_Chain":
        first = left.parsers if isinstance(left, cls) else (left,)
        second = right.parsers if isinstance(right, cls) else (right,)
        return cls(first + second)

    def _parse(self, value: str) -> dict[str, Any]:
        for parser in self.parsers:
            try:
                return parser.parse(value)
            except ParseMismatch:
                continue
        raise ParseMismatch("Input did not match any pattern")
