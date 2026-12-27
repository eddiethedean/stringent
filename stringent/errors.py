"""Errors raised by Stringent parsers."""


class StringentError(Exception):
    """Base class for Stringent failures."""


class ParseMismatch(StringentError, ValueError):  # noqa: N818
    """The input did not match. A chain can try its next parser."""


class ParseLimitError(StringentError):
    """A parser exceeded its resource limit. Stop all fallback."""


class ParseConfigError(StringentError):
    """A parser configuration or return value violates the parser contract."""


class PatternSyntaxError(ParseConfigError):
    """A parser definition is invalid."""


class ParseConversionError(StringentError, ValueError):
    """A parser matched input but could not convert its value."""
