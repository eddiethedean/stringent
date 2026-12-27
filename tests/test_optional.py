from typing import Annotated
from unittest.mock import patch

import formatparse
import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from stringent import Format, ParsableModel, ParseConversionError, ParseMismatch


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


@given(
    st.sampled_from(["prefix ", "wrong ", ""]),
    st.sampled_from(["", "main|"]),
    st.one_of(st.integers(min_value=-(2**65), max_value=2**65).map(str), st.just("invalid")),
)
@example("", "", "9223372036854775808")
@example("prefix ", "", "9223372036854775808")
@example("prefix ", "main|", "-9223372036854775809")
def test_optional_conversion_matches_explicit_alternatives(
    prefix: str, tag: str, number: str
) -> None:
    optional = Format("prefix {name}|{tag?}|{id:d}")
    explicit = Format("prefix {name}|{tag}|{id:d}") | Format("prefix {name}|{id:d}")
    fallback = Format("{text}")
    text = f"{prefix}x|{tag}{number}"
    for actual, expected in ((optional, explicit), (optional | fallback, explicit | fallback)):
        try:
            fields = expected.parse(text)
        except (ParseMismatch, ParseConversionError) as exc:
            with pytest.raises(type(exc)):
                actual.parse(text)
        else:
            assert actual.parse(text) == fields


def test_optional_planning_does_not_compile_or_execute_formats() -> None:
    from stringent._optional import suffix_pattern, variations

    pattern = "prefix {name}|{tag?}|{id:d}"
    with patch.object(formatparse, "compile", side_effect=AssertionError):
        assert suffix_pattern(pattern) == "{}|{id:d}"
        assert list(variations(pattern, "prefix x|42")) == ["prefix {name}|{id:d}"]


def test_inconclusive_suffix_probe_allows_matching_the_actual_layout() -> None:
    from stringent._cache import compile_variation

    parser = Format("prefix {name}|{tag?}|{id:d}")

    def compile_candidate(pattern: str) -> formatparse.FormatParser:
        if pattern == "{}|{id:d}":
            raise OverflowError("inconclusive probe")
        return compile_variation(pattern)

    with patch("stringent.format.compile_variation", side_effect=compile_candidate):
        assert parser.parse("prefix x|42") == {"name": "x", "id": 42}
