"""Regular expression extraction."""

import re
from dataclasses import dataclass, field
from typing import Any

from stringent.errors import ParseMismatch, PatternSyntaxError
from stringent.patterns import Pattern


@dataclass(frozen=True, slots=True)
class Regex(Pattern):
    """Match the entire trimmed input with a regex containing named groups."""

    pattern: str
    _compiled: re.Pattern[str] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        try:
            compiled = re.compile(self.pattern)
        except (re.error, OverflowError) as exc:
            raise PatternSyntaxError(f"Invalid regex pattern: {exc}") from exc
        if not compiled.groupindex:
            raise PatternSyntaxError("Regex pattern must contain named groups")
        object.__setattr__(self, "_compiled", compiled)

    def parse(self, value: str) -> dict[str, Any]:
        """Return trimmed named captures, omitting unmatched optional groups."""
        if not isinstance(value, str):
            raise TypeError(f"Expected string, got {type(value).__name__}")
        match = self._compiled.fullmatch(value.strip())
        if match is None:
            raise ParseMismatch(f"Input does not match regex pattern {self.pattern!r}")
        return {k: v.strip() for k, v in match.groupdict().items() if v is not None}
