"""Format extraction using compiled patterns and optional layouts."""

from dataclasses import dataclass, field
from typing import Any

import formatparse

from stringent._cache import compile_format, compile_variation
from stringent._optional import split_pattern, strip_input, suffix_pattern, variations
from stringent.errors import ParseConversionError, ParseMismatch
from stringent.parser import Parser


def _possible_suffix(pattern: str, text: str) -> bool:
    """Prune only definite mismatches. A probe cannot establish a conversion failure."""
    check = suffix_pattern(pattern)
    if check is None or "\n" in text:
        return True
    try:
        return compile_variation(check).parse(text, evaluate_result=False) is not None
    except (ValueError, OverflowError):
        return True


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

    def _parse(self, value: str) -> dict[str, Any]:
        """Extract fields, trimming strings and omitting blank optional values."""
        text = strip_input(self.pattern, value) if self._optional else value.strip()
        try:
            result = self._compiled.parse(text)
            if result is None and self._optional and _possible_suffix(self.pattern, text):
                for variation in variations(self.pattern, text):
                    normalized, optional = split_pattern(variation)
                    candidate = strip_input(variation, value) if optional else value.strip()
                    result = compile_variation(normalized).parse(candidate)
                    if result is not None:
                        break
        except (ValueError, OverflowError) as exc:
            raise ParseConversionError(str(exc)) from exc
        if result is None:
            raise ParseMismatch(f"Input does not match pattern {self.pattern!r}")
        parsed = {k: v.strip() if isinstance(v, str) else v for k, v in result.named.items()}
        for name in self._optional:
            if parsed.get(name) == "":
                del parsed[name]
        return parsed
