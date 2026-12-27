"""JSON object extraction."""

import json
from dataclasses import dataclass
from typing import Any, Never

from stringent.errors import ParseConversionError, ParseLimitError, ParseMismatch
from stringent.parser import Parser


def _reject_constant(token: str) -> Never:
    raise ParseMismatch(f"Invalid JSON constant: {token}")


@dataclass(frozen=True, slots=True)
class Json(Parser):
    """Decode JSON objects. Arrays and scalar values are mismatches."""

    def _parse(self, value: str) -> dict[str, Any]:
        """Decode a single object and preserve its JSON value types."""
        try:
            data = json.loads(value, parse_constant=_reject_constant)
        except ParseMismatch:
            raise
        except json.JSONDecodeError as exc:
            raise ParseMismatch(f"Invalid JSON string: {exc}") from exc
        except RecursionError as exc:
            raise ParseLimitError("JSON nesting limit exceeded") from exc
        except (ValueError, OverflowError) as exc:
            raise ParseConversionError(str(exc)) from exc
        if not isinstance(data, dict):
            raise ParseMismatch("JSON value must be an object")
        return data
