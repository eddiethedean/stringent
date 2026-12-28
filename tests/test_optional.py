from typing import Annotated
from unittest.mock import patch

import formatparse
import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import BaseModel

from stringent import Format, ParseConversionError, ParseMismatch, PatternSyntaxError
from stringent._optional import variations
from tests.strategies import field_text


def test_optional_fields_in_pattern() -> None:
    """Test optional fields in patterns."""

    class Info(BaseModel):
        name: str
        age: int | None = None
        city: str

    class Record(BaseModel):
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
    with pytest.raises(ParseMismatch):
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
    from stringent._optional import suffix_pattern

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


@pytest.mark.parametrize("padding", ["", " ", "   "])
def test_blank_edge_fields(padding: str) -> None:
    assert Format("{name} | {age?}").parse(f"Bob |{padding}") == {"name": "Bob"}
    assert Format("{age?} | {name}").parse(f"{padding}| Bob") == {"name": "Bob"}


def test_blank_trailing_fields() -> None:
    assert Format("{name}, {age?}").parse("Bob,") == {"name": "Bob"}
    assert Format("{name} | {age?} | {city?}").parse("Bob | 42 |") == {"name": "Bob", "age": "42"}


@given(
    st.sampled_from([", ", " | ", " / ", " -> "]),
    st.sampled_from(["Ada", "東京", "Åsa"]),
    st.sampled_from(["", " ", "\t"]),
)
@example(", ", "Ada", "")
def test_optional_edges_match_explicit_layouts(separator: str, name: str, padding: str) -> None:
    pattern = Format(separator.join(("{title?}", "{name}", "{suffix?}")))
    for text, explicit in (
        (name, Format("{name}")),
        (name + separator + padding, Format("{name}" + separator + "{suffix?}")),
        (padding + separator + name, Format("{title?}" + separator + "{name}")),
    ):
        assert pattern.parse(text) == explicit.parse(text) == {"name": name}


@pytest.mark.parametrize("pattern", ["{code}|{code?}", "{code?}|{code}", "{code:d}|{code?}"])
def test_reject_conflicting_optional_and_required_names(pattern: str) -> None:
    with pytest.raises(PatternSyntaxError, match="code"):
        Format(pattern)


def test_consistent_repeated_names_and_escaped_literals() -> None:
    assert Format("{code}|{code}").parse("|") == {"code": ""}
    assert Format("{code?}|{code?}").parse("|") == {}
    assert Format("{{code}} {code?}").parse("{code} X") == {"code": "X"}
    assert Format("{{code?}} {code}").parse("{code?} X") == {"code": "X"}


@pytest.mark.parametrize(
    ("pattern", "present"), [("{title?} Smith", "Dr Smith"), ("Smith {title?}", "Smith Dr")]
)
def test_single_optional_next_to_fixed_text(pattern: str, present: str) -> None:
    parser = Format(pattern)
    assert parser.parse(present) == {"title": "Dr"}
    for text in ("Smith", " Smith", "Smith ", "  smith  "):
        assert (parser | Format("{raw}")).parse(text) == {}
    with pytest.raises(ParseMismatch):
        parser.parse("Jones")


def test_repeated_fields_constrain_which_optional_can_be_omitted() -> None:
    pattern = Format("{id}|{middle?}|{id}|{tail?}")
    assert pattern.parse("a|a|b") == {"id": "a", "tail": "b"}
    assert pattern.parse("a|b|a") == {"id": "a", "middle": "b"}


@given(
    st.sampled_from([" ", "\t", ", ", " | ", "::", " / "]),
    st.sampled_from([" ", "\t", "\n", "  "]),
    st.integers(0, 999),
    st.sampled_from(["first", "middle", "last"]),
)
@example(" ", "\t", 31, "middle")
def test_optional_layout_equivalence(
    separator: str, whitespace: str, age: int, position: str
) -> None:
    fields = ["{name}", "{age:d}"]
    explicit = Format(separator.join(fields))
    fields.insert({"first": 0, "middle": 1, "last": 2}[position], "{title?}")
    optional = Format(separator.join(fields))
    actual = separator.replace("\t", " ").replace(" ", whitespace)
    text = f"Ada{actual}{age}"
    try:
        expected = explicit.parse(text)
    except ParseMismatch:
        with pytest.raises(ParseMismatch):
            optional.parse(text)
    else:
        assert optional.parse(text) == expected


def test_whitespace_does_not_select_a_broader_parser() -> None:
    parser = Format("{name} {title?} {age:d}") | Format("{name}")
    assert parser.parse("Ada\t31") == {"name": "Ada", "age": 31}


@given(
    st.sampled_from(["|", ",", "::", "/"]),
    st.sampled_from(["", " ", "\t", "\n"]),
    st.sampled_from([" ", "  ", "\t", "\n", "\t  "]),
)
@example("|", " ", "\t")
def test_blank_leading_field_equivalence(marker: str, padding: str, whitespace: str) -> None:
    parser = Format("{age?} " + marker + " {name}")
    text = padding + marker + whitespace + "Bob"
    assert parser.parse(text) == Format("{name}").parse("Bob")


@given(st.sampled_from(["|", "AT", "::", "{{"]), st.booleans(), st.booleans())
def test_blank_edge_equivalence(marker: str, leading: bool, typed: bool) -> None:
    field = "{id:d}" if typed else "{name}"
    value = "7" if typed else "Ada"
    literal = marker.lower().replace("{{", "{")
    if leading:
        pattern = "{first?} / {second?} " + marker + " " + field
        text = f" {literal} {value}"
    else:
        pattern = field + " " + marker + " {first?} / {second?}"
        text = f"{value} {literal} "
    expected = Format(field).parse(value)
    assert (Format(pattern) | Format("{raw}")).parse(text) == expected
    assert Format(pattern).parse(text.strip()) == expected


@given(field_text, field_text, field_text)
@example("Åsa", "\u2003", "台北")
def test_optional_blank_present_and_absent(name: str, title: str, city: str) -> None:
    parser = Format("{name}|{title?}|{city}")
    required = {"name": name.strip(), "city": city.strip()}
    assert parser.parse(f"{name}|{city}") == required
    optional = {"title": title.strip()} if title.strip() else {}
    assert parser.parse(f"{name}|{title}|{city}") == {**required, **optional}


@pytest.mark.parametrize("required", ["{code!s}", "{code!r}", "{code }"])
def test_backend_names_cannot_bypass_optionality_checks(required: str) -> None:
    assert Format(required).parse("") == {"code": ""}
    for pattern in (required + "|{code?}", "{code?}|" + required):
        with pytest.raises(PatternSyntaxError, match="code"):
            Format(pattern)


@pytest.mark.parametrize(
    "pattern",
    ["{person:{age:d}}|{tag?}", "{tag?}|{person:{age:d}}", "{person:{age?}}"],
)
def test_nested_specs_with_optional_fields_fail_at_definition(pattern: str) -> None:
    with pytest.raises(PatternSyntaxError, match="Nested"):
        Format(pattern)


def test_optional_captures_inside_escaped_braces() -> None:
    parser = Format("{{{name?}}}")
    assert parser.parse("{Ada}") == {"name": "Ada"}
    assert parser.parse("{}") == {}


@pytest.mark.parametrize("field", ["{code:}", "{code!s}", "{row[code]}", "{code}"])
def test_optional_layout_preserves_backend_spelling(field: str) -> None:
    pattern = "{{x}}λ" + field + "|{tag?}|{id:d}"
    parser = Format(pattern)
    assert list(variations(pattern, "{x}λtest|3")) == ["{{x}}λ" + field + "|{id:d}"]
    expected = Format("{{x}}λ" + field + "|{id:d}").parse("{x}λtest|3")
    assert parser.parse("{x}λtest|3") == expected
    assert parser.parse("{x}λtest|a|3") == {**expected, "tag": "a"}


def test_optional_marker_in_literal_never_creates_a_field() -> None:
    assert Format("{{literal?}}").parse("{literal?}") == {}
    parser = Format("{{literal?}}:{name}|{tag?}")
    assert parser.parse("{literal?}:Ada") == {"name": "Ada"}


@pytest.mark.parametrize("pattern", ["{tag?}|{id:d}}", "{tag?}|{id!}", "{id|{tag?}"])
def test_invalid_optional_layout_is_a_syntax_error(pattern: str) -> None:
    with pytest.raises(PatternSyntaxError):
        Format(pattern)


@pytest.mark.parametrize("separator", [" | ", " = ", " :: "])
def test_blank_required_edges_preserve_the_full_layout(separator: str) -> None:
    from pydantic import TypeAdapter, ValidationError

    class Person(BaseModel):
        name: str
        age: int | None = None

    for pattern, text in [
        ("{name}" + separator + "{age?}", separator + "42"),
        ("{age?}" + separator + "{name}", "42" + separator),
    ]:
        parser = Format(pattern)
        assert parser.parse(text) == {"name": "", "age": "42"}
        adapter = TypeAdapter(Annotated[Person, parser])
        assert adapter.validate_python(text) == Person(name="", age=42)
        with pytest.raises(ValidationError) as error:
            adapter.validate_python(text.replace("42", "invalid"))
        assert error.value.errors()[0]["loc"] == ("age",)
        assert parser.parse(separator) == {"name": ""}


def test_blank_required_edges_and_omitted_middle() -> None:
    parser = Format("{name} | {age?} | {city}")
    assert parser.parse(" | London") == {"name": "", "city": "London"}
    assert parser.parse("Ada | ") == {"name": "Ada", "city": ""}


@pytest.mark.parametrize(
    ("pattern", "text"),
    [
        ("{name} | {age?} / {city?}", " | bad"),
        ("{age?} / {city?} | {name}", "bad | "),
        ("{title?} / {name} | {age?}", " | bad"),
        ("{age?} | {name} / {city?}", "bad | "),
    ],
)
def test_blank_required_edge_in_partial_layout(pattern: str, text: str) -> None:
    from pydantic import TypeAdapter, ValidationError

    class Person(BaseModel):
        name: str
        age: int | None = None
        city: str | None = None

    parser = Format(pattern)
    assert parser.parse(text) == {"name": "", "age": "bad"}
    adapter = TypeAdapter(Annotated[Person, parser])
    with pytest.raises(ValidationError) as caught:
        adapter.validate_python(text)
    assert caught.value.errors()[0]["loc"] == ("age",)
    assert adapter.validate_python(text.replace("bad", "42")) == Person(name="", age=42)


class StockLine(BaseModel):
    sku: str
    quantity: int | None = None


@given(
    st.sampled_from([" | ", " :: ", " -> ", " AT "]),
    st.integers(2, 6),
    st.sampled_from([" ", "  ", "\t"]),
    st.integers(0, 9999),
)
@example(" | ", 2, " ", 12)
def test_omitted_prefix_preserves_required_edge(
    separator: str, omitted: int, padding: str, quantity: int
) -> None:
    from pydantic import TypeAdapter, ValidationError

    # The separator inside the omitted prefix also appears after the SKU.
    # Only the slash could have introduced the required SKU.
    prefix = separator.join(f"{{location{i}?}}" for i in range(omitted))
    short = "{sku}" + separator + "{quantity?}"
    parser = Format(prefix + " / " + short)
    adapter = TypeAdapter(Annotated[StockLine, parser])
    for raw in (str(quantity), "bad"):
        text = padding + separator.lstrip() + raw
        assert parser.parse(text) == Format(short).parse(text) == {"sku": "", "quantity": raw}
        if raw == "bad":
            with pytest.raises(ValidationError) as error:
                adapter.validate_python(text)
            assert error.value.errors()[0]["loc"] == ("quantity",)
        else:
            assert adapter.validate_python(text) == StockLine(sku="", quantity=quantity)


@given(
    st.sampled_from([" | ", " :: ", " -> "]),
    st.integers(1, 5),
    st.booleans(),
    st.booleans(),
)
def test_partial_layout_edge_precedence(
    separator: str, omitted: int, leading: bool, ambiguous: bool
) -> None:
    extras = " / ".join(f"{{extra{i}?}}" for i in range(omitted))
    boundary = separator if ambiguous else " + "
    if leading:
        pattern = extras + boundary + "{sku}" + separator + "{quantity?}"
        text = separator + "12"
    else:
        pattern = "{quantity?}" + separator + "{sku}" + boundary + extras
        text = "12" + separator
    expected = {"sku": "12"} if ambiguous else {"sku": "", "quantity": "12"}
    assert Format(pattern).parse(text) == expected


@given(
    st.sampled_from([", ", " | ", " / "]),
    st.sampled_from(["", " ", "\t"]),
    st.sampled_from(["", " ", "\t"]),
)
def test_padding_preserves_leftmost_optional_tie(separator: str, left: str, right: str) -> None:
    parser = Format(separator.join(("{title?}", "{name}", "{suffix?}")))
    assert parser.parse(left + "Dr" + separator + "Lee" + right) == {
        "title": "Dr",
        "name": "Lee",
    }
    assert parser.parse(left + "Lee" + separator + right) == {"name": "Lee"}
