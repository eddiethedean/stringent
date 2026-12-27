from typing import Annotated
from unittest.mock import patch

import formatparse
import pytest

from stringent import Format, ParsableModel


def test_optional_fields_in_pattern() -> None:
    """Test optional fields in patterns."""

    from pydantic import BaseModel

    class Info(BaseModel):
        name: str
        age: int | None = None
        city: str

    class Record(ParsableModel):
        info: Annotated[Info, Format("{name} | {age?} | {city}")]

    # Works with all fields
    record1 = Record(info="Alice | 30 | NYC")  # type: ignore[arg-type]
    assert record1.info.name == "Alice"
    assert record1.info.age == 30
    assert record1.info.city == "NYC"

    # Works with missing optional field
    record2 = Record(info="Bob | NYC")  # type: ignore[arg-type]
    assert record2.info.name == "Bob"
    assert record2.info.age is None
    assert record2.info.city == "NYC"


@pytest.mark.parametrize("separator", [" ", ", ", "|", " | ", ":::", " -> "])
@pytest.mark.parametrize("position", [0, 1, 2])
def test_missing_optional_field_preserves_separator(separator: str, position: int) -> None:
    fields = ["{name}", "{city}"]
    fields.insert(position, "{age?}")
    pattern = Format(separator.join(fields))
    assert pattern.parse(f"Bob{separator}NYC") == {"name": "Bob", "city": "NYC"}
    with pytest.raises(ValueError):
        pattern.parse("Bob")


def test_multiple_optional_fields() -> None:
    pattern = Format("{name}, {age?}, {city?}, {country}")
    assert pattern.parse("Bob, US") == {"name": "Bob", "country": "US"}
    assert pattern.parse("Bob, 30, US") == {"name": "Bob", "age": "30", "country": "US"}
    assert pattern.parse("Bob, 30, NYC, US") == {
        "name": "Bob",
        "age": "30",
        "city": "NYC",
        "country": "US",
    }


def test_empty_optional_values_are_omitted() -> None:
    assert Format("{first?},{last?}").parse("") == {}
    assert Format("{name} | {age?}").parse("  Bob | ") == {"name": "Bob"}
    assert Format("{age?} | {name}").parse(" | Bob  ") == {"name": "Bob"}
    assert Format("{name} {age?}").parse("  Bob  ") == {"name": "Bob"}
    assert Format("{first},{middle?},{last}").parse("Ada,,Lovelace") == {
        "first": "Ada",
        "last": "Lovelace",
    }


def test_optional_layout_reuse() -> None:
    fields = [f"{{extra{i}?}}" for i in range(20)]
    with patch.object(formatparse, "compile", wraps=formatparse.compile) as compile_pattern:
        pattern = Format(",".join(["{start}", *fields, "{end}"]))
        assert pattern.parse("a,b") == {"start": "a", "end": "b"}
        assert pattern.parse("c,d") == {"start": "c", "end": "d"}
        # Only the original pattern and the matching fallback need compilation.
        assert compile_pattern.call_count == 2


def test_non_adjacent_optional_fields_preserve_literals_and_types() -> None:
    pattern = Format("Entry [{prefix?}::{id:d}::{city}::{suffix?}]")
    assert pattern.parse("Entry [7::NYC]") == {"id": 7, "city": "NYC"}
    assert pattern.parse("Entry [7::NYC::US]") == {"id": 7, "city": "NYC", "suffix": "US"}


def test_optional_fields_with_different_separators() -> None:
    pattern = Format("{name}, {title?} | {city} / {country?}")
    assert pattern.parse("Bob | NYC") == {"name": "Bob", "city": "NYC"}
    assert pattern.parse("Bob | NYC / US") == {"name": "Bob", "city": "NYC", "country": "US"}
