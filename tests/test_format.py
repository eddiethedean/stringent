import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from stringent import Format, Json, ParseConversionError, ParseMismatch, PatternSyntaxError
from tests.strategies import field_text, padding


@given(field_text, padding)
@example("café e\u0301 東京 مرحبا 👩🏽‍🚀", "\u00a0\u2003")
@example("x" * 10_000, "\t")
@example("", "")
@example("  ", "\u3000")
def test_unicode_and_whitespace(text: str, space: str) -> None:
    padded = space + text + space
    expected = text.strip()
    assert Format("{value}").parse(padded) == {"value": expected}
    assert Format("[{value}]").parse(f"[{padded}]") == {"value": expected}
    assert Format("{value?}").parse(padded) == ({"value": expected} if expected else {})


@given(st.lists(field_text, min_size=1, max_size=10))
def test_many_fields(values: list[str]) -> None:
    pattern = Format("|".join(f"{{field{i}}}" for i in range(len(values))))
    assert pattern.parse("|".join(values)) == {
        f"field{i}": value.strip() for i, value in enumerate(values)
    }


@given(field_text, st.one_of(st.integers(), st.floats(allow_nan=False, allow_infinity=False)))
@example("Zürich", -42)
def test_untyped_fields_preserve_numeric_text(name: str, number: int | float) -> None:
    parser = Format("{name}|{number}")
    assert parser.parse(f"{name}|{number}") == {"name": name.strip(), "number": str(number)}
    with pytest.raises(ParseMismatch):
        parser.parse(name)


def test_typed_captures_preserve_numbers() -> None:
    result = Format("{name}|{count:d}|{rate:f}").parse("  Zoë  |42|1.25")
    assert result == {"name": "Zoë", "count": 42, "rate": 1.25}
    assert isinstance(result["count"], int)
    assert isinstance(result["rate"], float)


def test_parse_pattern_or_with_invalid_type() -> None:
    assert Format("{name}").__or__(42) is NotImplemented  # type: ignore[operator]


def test_embedded_null_stops_fallback() -> None:
    with pytest.raises(ParseConversionError):
        (Format("{value}") | Json()).parse("a\x00b")


@pytest.mark.parametrize(
    ("leaf", "child"),
    [
        ("{person}", "{person[age]:d}"),
        ("{person?}", "{person[age]}"),
        ("{person[address]}", "{person[address][city]}"),
        ("{person}", "{person[address][city]}"),
    ],
)
def test_conflicting_dictionary_paths_are_rejected(leaf: str, child: str) -> None:
    for pattern in (leaf + "|" + child, child + "|" + leaf):
        with pytest.raises(PatternSyntaxError, match="person"):
            Format(pattern)


def test_disjoint_capture_paths_remain_distinct() -> None:
    parser = Format("{person.name}|{person[name]}|{person[age]:d}")
    assert parser.parse("Alias|Ada|42") == {
        "person.name": "Alias",
        "person": {"name": "Ada", "age": 42},
    }
    with pytest.raises(PatternSyntaxError):
        Format("{person[]}")


def test_nested_captures_trim_text_at_every_depth() -> None:
    parser = Format("{user[name]}|{user[address][city]}|{user[age]:d}")
    assert parser.parse(" Ada  |  London  |42") == {
        "user": {"name": "Ada", "address": {"city": "London"}, "age": 42}
    }
