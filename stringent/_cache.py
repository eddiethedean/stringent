"""Keep frequently used formats separate from short-lived optional layouts."""

from functools import lru_cache

import formatparse

from stringent.errors import PatternSyntaxError


def _compile(pattern: str) -> formatparse.FormatParser:
    try:
        return formatparse.compile(pattern)
    except ValueError as exc:
        raise PatternSyntaxError(str(exc)) from exc


compile_format = lru_cache(maxsize=128)(_compile)
compile_variation = lru_cache(maxsize=256)(_compile)
