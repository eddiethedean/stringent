"""Format extraction using compiled patterns and optional layouts."""

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

import formatparse

from stringent._cache import compile_format, compile_variation
from stringent._optional import split_pattern, strip_input, suffix_pattern, variations
from stringent.errors import ParseConversionError, ParseMismatch, PatternSyntaxError
from stringent.parser import Parser


def _check_captures(compiled: formatparse.FormatParser, optional: Counter[str]) -> None:
    """Check output keys using the backend's interpretation of each field."""
    names = Counter(field["name"] for field in compiled.field_constraints if field["name"])
    for name, count in optional.items():
        if names[name] != count:
            raise PatternSyntaxError(f"Field {name!r} cannot be both required and optional")
    for name in names:
        if not name or "[" not in name:
            continue
        if not re.fullmatch(r"[^\[\]]+(?:\[[^\[\]]+\])+", name):
            raise PatternSyntaxError(f"Invalid bracketed field {name!r}")
        for index, char in enumerate(name):
            if char == "[" and name[:index] in names:
                raise PatternSyntaxError(f"Field {name[:index]!r} conflicts with {name!r}")


def _trim(value: Any) -> Any:
    """Apply the same whitespace rules to direct and bracketed captures."""
    if isinstance(value, dict):
        return {key: _trim(item) for key, item in value.items()}
    return value.strip() if isinstance(value, str) else value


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
        compiled = compile_format(normalized)
        _check_captures(compiled, optional)
        object.__setattr__(self, "_compiled", compiled)
        object.__setattr__(self, "_optional", frozenset(optional))

    def _parse(self, value: str) -> dict[str, Any]:
        """Extract fields, trimming strings and omitting blank optional values."""
        text = strip_input(self.pattern, value) if self._optional else value.strip()
        try:
            result = self._compiled.parse(text)
            if result is None and self._optional and _possible_suffix(self.pattern, text):
                for variation in variations(self.pattern, text):
                    normalized, optional = split_pattern(variation)
                    candidate = (
                        strip_input(variation, value, original=self.pattern)
                        if optional
                        else text.strip()
                    )
                    compiled = compile_variation(normalized)
                    result = compiled.parse(candidate)
                    if result is None and not optional and candidate != value:
                        result = compiled.parse(value)
                    if result is not None:
                        break
        except (ValueError, OverflowError) as exc:
            raise ParseConversionError(str(exc)) from exc
        if result is None:
            raise ParseMismatch(f"Input does not match pattern {self.pattern!r}")
        parsed = {k: _trim(v) for k, v in result.named.items()}
        for name in self._optional:
            if parsed.get(name) == "":
                del parsed[name]
        return parsed
