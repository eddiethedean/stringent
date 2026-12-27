"""JSON object extraction for mixed-format parser chains."""

from dataclasses import dataclass
from typing import Any

from pydantic_core import from_json

from stringent.errors import ParseConversionError, ParseLimitError, ParseMismatch
from stringent.parser import Parser


@dataclass(frozen=True, slots=True)
class Json(Parser):
    """Extract a JSON object before trying other text patterns."""

    def _parse(self, value: str) -> dict[str, Any]:
        try:
            data = from_json(value, allow_inf_nan=False)
        except ValueError as exc:
            # pydantic-core reports syntax, numeric and nesting failures through
            # ValueError. Match the reason independently of the line and column.
            reason = str(exc).partition(" at line ")[0]
            if reason == "recursion limit exceeded":
                raise ParseLimitError("JSON nesting limit exceeded") from exc
            if reason == "number out of range":
                raise ParseConversionError(str(exc)) from exc
            raise ParseMismatch(f"Invalid JSON string: {exc}") from exc
        except TypeError as exc:
            # A Python str containing an unpaired surrogate cannot be UTF-8 encoded.
            # Parser.parse has already checked that the input is a string.
            raise ParseMismatch("Invalid JSON string encoding") from exc
        if not isinstance(data, dict):
            raise ParseMismatch("JSON value must be an object")
        return data
