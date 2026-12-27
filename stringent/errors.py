"""Errors raised by Stringent parsers."""


class StringentError(Exception):
    """Base class for Stringent failures."""


class PatternSyntaxError(StringentError, ValueError):
    """A parser definition is invalid."""


class ParseMismatch(StringentError, ValueError):  # noqa: N818
    """The input did not match. A chain can try its next parser."""


class ParseLimitError(StringentError):
    """A parser exceeded its resource limit. Stop all fallback."""


class ParseConfigError(StringentError):
    """A parser configuration or return value violates the parser contract."""


class ParseConversionError(StringentError, ValueError):
    """A built-in parser matched input but could not convert its value."""
