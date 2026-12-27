"""JSON object extraction."""

import json
from dataclasses import dataclass
from typing import Any

from stringent.errors import ParseConversionError, ParseLimitError, ParseMismatch
from stringent.patterns import Pattern


@dataclass(frozen=True, slots=True)
class Json(Pattern):
    """Decode JSON objects. Arrays and scalar values are mismatches."""

    def parse(self, value: str) -> dict[str, Any]:
        """Decode a single object and preserve its JSON value types."""
        if not isinstance(value, str):
            raise TypeError(f"Expected string, got {type(value).__name__}")
        try:
            data = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ParseMismatch(f"Invalid JSON string: {exc}") from exc
        except RecursionError as exc:
            raise ParseLimitError("JSON nesting limit exceeded") from exc
        except (ValueError, OverflowError) as exc:
            raise ParseConversionError(str(exc)) from exc
        if not isinstance(data, dict):
            raise ParseMismatch("JSON value must be an object")
        return data
