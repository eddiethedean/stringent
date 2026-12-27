import re
import sys
from typing import Annotated, Any

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import BaseModel, TypeAdapter

from stringent import Format, ParseMismatch, Parser, PatternSyntaxError, Regex


def test_regex_parsing() -> None:
    """Test regex parsing pattern."""

    class LogEntry(BaseModel):
        timestamp: str
        level: str
        message: str

    class Record(BaseModel):
        entry: Annotated[
            LogEntry, Regex(r"(?P<timestamp>\d{4}-\d{2}-\d{2}) \[(?P<level>\w+)\] (?P<message>.*)")
        ]

    # Parse log line
    record = Record(entry="2024-01-15 [ERROR] Database connection failed")  # type: ignore[arg-type]
    assert record.entry.timestamp == "2024-01-15"
    assert record.entry.level == "ERROR"
    assert record.entry.message == "Database connection failed"


def test_regex_does_not_discard_a_suffix() -> None:
    first = Regex(r"(?P<id>\d+)")
    with pytest.raises(ParseMismatch):
        first.parse("42:Alice")
    assert (first | Format("{id}:{name}")).parse("42:Alice") == {"id": "42", "name": "Alice"}


def test_deeply_nested_regex_is_a_configuration_error() -> None:
    depth = sys.getrecursionlimit()
    pattern = "(" * depth + "(?P<name>x)" + ")" * depth
    with pytest.raises(PatternSyntaxError) as caught:
        Regex(pattern)
    assert isinstance(caught.value.__cause__, RecursionError)


def test_oversized_regex_is_a_configuration_error() -> None:
    limit = sys.get_int_max_str_digits()
    if not limit:
        pytest.skip("integer digit limit disabled")
    pattern = "(?P<id>a{" + "9" * (limit + 1) + "})"

    class Lazy(Parser):
        def _parse(self, value: str) -> dict[str, Any]:
            return Regex(pattern).parse(value)

    with pytest.raises(PatternSyntaxError):
        Regex(pattern)
    with pytest.raises(PatternSyntaxError):
        TypeAdapter(Annotated[dict[str, str], Lazy()] | str).validate_python("a")


@given(st.text(), st.booleans())
@example("", False)
@example("  Ada  ", False)
@example("\u2003東京\t", True)
def test_regex_captures_match_fullmatch(value: str, suffix: bool) -> None:
    pattern = r"(?s)\[(?P<value>.*?)\](?:#(?P<id>\d+))?"
    text = f"  [{value}]" + ("#123" if suffix else "") + "\t"
    match = re.fullmatch(pattern, text.strip())
    assert match is not None
    expected = {k: v.strip() for k, v in match.groupdict().items() if v is not None}
    parser = Regex(pattern)
    assert parser.parse(text) == expected
    assert TypeAdapter(Annotated[dict[str, str], parser]).validate_python(text) == expected
    with pytest.raises(ParseMismatch):
        parser.parse(text + "!")


@given(
    st.text(max_size=20), st.sampled_from([r"\w+", r"\d{1,4}", r"[^:]*", r"(?:ab|é)+"]), st.text()
)
@example("item:", r"\d{1,4}", "2026")
@example("", r"\w+", "Ελλάδα")
def test_regex_generated_patterns(prefix: str, expression: str, text: str) -> None:
    pattern = re.escape(prefix) + f"(?P<value>{expression})"
    parser = Regex(pattern)
    match = re.fullmatch(pattern, (prefix + text).strip())
    if match is None:
        with pytest.raises(ParseMismatch):
            parser.parse(prefix + text)
    else:
        assert parser.parse(prefix + text) == {"value": match["value"].strip()}


@given(st.text(max_size=20), st.sampled_from(["(", "[", "(?P<0>x)", "(?P<value>x)"]))
def test_invalid_regex_and_missing_names(prefix: str, invalid: str) -> None:
    literal = re.escape(prefix)
    pattern = literal + "(?P<value>x)" + invalid
    with pytest.raises(re.error):
        re.compile(pattern)
    with pytest.raises(PatternSyntaxError):
        Regex(pattern)
    with pytest.raises(PatternSyntaxError, match="named groups"):
        Regex(literal)


def test_regex_diagnostics_include_the_reason_and_pattern() -> None:
    with pytest.raises(PatternSyntaxError) as invalid:
        Regex("(")
    assert isinstance(invalid.value.__cause__, re.error)
    assert str(invalid.value.__cause__) in str(invalid.value)
    with pytest.raises(PatternSyntaxError, match=r"^Regex pattern must contain named groups$"):
        Regex("literal")
    pattern = Regex(r"item=(?P<id>[0-9]+)")
    with pytest.raises(ParseMismatch) as mismatch:
        pattern.parse("private value")
    assert pattern.pattern in str(mismatch.value)
    assert "private value" not in str(mismatch.value)
