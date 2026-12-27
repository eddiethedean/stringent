"""Measure complete parsing calls, including expected failures."""

import pytest

from stringent import Format, ParsableModel, ParseMismatch


class Entry(ParsableModel):
    parser = Format("{id:d} | {city}")
    id: int
    city: str


def test_model(benchmark):
    assert benchmark(Entry.model_validate, "7 | Rome") == Entry(id=7, city="Rome")


@pytest.mark.parametrize("count", [6, 10, 20])
def test_malformed_suffix(benchmark, count):
    pattern = Format("{id}" + "".join(f":{i}={{x{i}?}}" for i in range(count)) + "|{last:d}")
    value = "A" + "".join(f":{i}=a" for i in range(count)) + "|Z"

    def reject():
        with pytest.raises(ParseMismatch):
            pattern.parse(value)

    benchmark(reject)


def test_optional(benchmark):
    pattern = Format("{name} | {age?} | {city}")
    assert benchmark(pattern.parse, "Ada | Rome") == {"name": "Ada", "city": "Rome"}


@pytest.mark.parametrize("size", [32, 256, 1024, 4096])
def test_trailing_text(benchmark, size):
    parser = Format("{name} | {message}")
    message = ("some text " * (size // 10 + 1))[: size - 1] + "x"
    assert benchmark(parser.parse, f"Ada | {message}") == {"name": "Ada", "message": message}


def test_integer_mismatch(benchmark):
    parser = Format("{id:d} | {city}")

    def reject():
        try:
            parser.parse("bad-42 | Rome")
        except ParseMismatch:
            return
        raise AssertionError("Expected a mismatched integer")

    benchmark(reject)
