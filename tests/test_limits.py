import sys
from unittest.mock import patch

import pytest

from stringent import (
    Format,
    Json,
    ParsableModel,
    ParseConversionError,
    ParseLimitError,
    ParseMismatch,
)
from stringent._optional import variations


def test_distinct_delimiters_yield_first_fallback_lazily() -> None:
    import tracemalloc

    fields = [f":{i}={{x{i}?}}" for i in range(14)]
    pattern = "{id}" + "".join(fields) + "|{last:d}"
    value = "A" + "".join(f":{i}=a" for i in range(14)) + "|Z"
    tracing = tracemalloc.is_tracing()
    if not tracing:
        tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        candidates = variations(pattern, value)
        assert next(candidates) == pattern.replace(fields[-1], "")
        assert tracemalloc.get_traced_memory()[0] - before < 1_000_000
    finally:
        if not tracing:
            tracemalloc.stop()


def test_invalid_numeric_tail_pruned_before_fallback() -> None:
    pattern = Format("{id}" + "".join(f":{i}={{x{i}?}}" for i in range(20)) + "|{last:d}")
    value = "A" + "".join(f":{i}=a" for i in range(20))
    with (
        patch("stringent.format.variations", side_effect=AssertionError),
        pytest.raises(ParseMismatch, match="does not match"),
    ):
        pattern.parse(value + "|Z")
    assert pattern.parse("A|4") == {"id": "A", "last": 4}


def test_json_limits_are_recoverable() -> None:
    class Guarded(ParsableModel):
        parser = Json() | Format("{name}")
        count: int

    if limit := sys.get_int_max_str_digits():
        boundary = '{"count":' + "9" * limit + "}"
        assert Json().parse(boundary) == {"count": 10**limit - 1}
        oversized = '{"count":' + "9" * (limit + 1) + "}"
        with pytest.raises(ParseConversionError):
            Json().parse(oversized)
        assert Guarded.try_validate(oversized).errors[0].type == "parse_conversion"
    # The C decoder's nesting threshold varies by Python version and platform.
    with patch("stringent.json.json.loads", side_effect=RecursionError):
        with pytest.raises(ParseLimitError):
            Json().parse("{}")
        assert Guarded.try_validate("{}").errors[0].type == "parse_limit"


def test_layout_limit() -> None:
    fields = "".join(f":{i}={{x{i}?}}" for i in range(14))
    pattern = "{id}" + fields + "|{last}!"
    value = "A" + "".join(f":{i}=a" for i in range(14)) + "|Z"
    candidates = variations(pattern, value)
    allowed = [next(candidates) for _ in range(256)]
    assert len(set(allowed)) == 256
    with pytest.raises(ParseLimitError, match="256 fallback layouts"):
        next(candidates)
    with pytest.raises(ParseLimitError, match="256 fallback layouts"):
        (Format(pattern) | Format("{raw}")).parse(value)


def test_step_limit() -> None:
    # With 13 distinct optional separators and two required prefix fields,
    # the search visits 32764 states before counting successful '#' probes.
    # Only the all-omitted layout can reach these markers before the first
    # optional separator. Each marker adds exactly one step.
    fields = "".join(f":{i}={{x{i}?}}" for i in range(13))
    pattern = Format("{start}~{id}" + fields + "#{a}#{b}#{c}#{d}#{e}|{last}!")
    suffix = "".join(f":{i}=a" for i in range(13))
    boundary = "B~A" + "#x" * 4 + suffix
    exhausted = "B~A" + "#x" * 5 + suffix
    with pytest.raises(ParseMismatch):
        pattern.parse(boundary)
    chain = pattern | Format("{raw}")
    assert chain.parse(boundary) == {"raw": boundary}
    with pytest.raises(ParseLimitError, match="32768 search steps"):
        chain.parse(exhausted)

    class Row(ParsableModel):
        parser = chain
        raw: str

    with pytest.raises(ParseLimitError, match="32768 search steps"):
        Row.model_validate(exhausted)
    result = Row.try_validate(exhausted)
    assert result.partial == {}
    assert [(e.field, e.type, e.input) for e in result.errors] == [("", "parse_limit", exhausted)]
