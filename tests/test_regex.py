from typing import Annotated

import pytest

from stringent import ParsableModel, Regex


def test_regex_parsing() -> None:
    """Test regex parsing pattern."""
    from pydantic import BaseModel

    class LogEntry(BaseModel):
        timestamp: str
        level: str
        message: str

    class Record(ParsableModel):
        entry: Annotated[
            LogEntry, Regex(r"(?P<timestamp>\d{4}-\d{2}-\d{2}) \[(?P<level>\w+)\] (?P<message>.*)")
        ]

    # Parse log line
    record = Record(entry="2024-01-15 [ERROR] Database connection failed")  # type: ignore[arg-type]
    assert record.entry.timestamp == "2024-01-15"
    assert record.entry.level == "ERROR"
    assert record.entry.message == "Database connection failed"


def test_regex_parse_pattern_non_string_input() -> None:
    """Test that Regex.parse raises TypeError for non-string input."""

    pattern = Regex(r"(?P<name>\w+)")

    with pytest.raises(TypeError, match="Expected string"):
        pattern.parse(123)  # type: ignore[arg-type]
