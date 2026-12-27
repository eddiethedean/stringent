"""Compare extraction, validation and mixed batches with precompiled schemas."""

import json
import tracemalloc
from datetime import date
from typing import Annotated, Any

import formatparse
import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError
from pydantic_core import from_json

from stringent import Format, Json, Regex


class Native(BaseModel):
    id: int
    city: str


Row = Annotated[Native, Json() | Format("{id:d}|{city}")]
row_adapter = TypeAdapter(Row)


class Nested(BaseModel):
    day: date
    rows: list[Row]


class Record(BaseModel):
    data: dict[str, Any]


DOCUMENT = '{"id":7,"city":"Rome"}'
PATTERN = "{id:d}|{city}"


@pytest.mark.parametrize("decode", [from_json, Json().parse], ids=["core", "stringent"])
def test_object(benchmark, decode):
    assert benchmark(decode, DOCUMENT) == {"id": 7, "city": "Rome"}


@pytest.mark.parametrize(
    "parse",
    [
        formatparse.compile(PATTERN).parse,
        Format(PATTERN).parse,
        Regex(r"(?P<id>\d+)\|(?P<city>.+)").parse,
    ],
    ids=["formatparse", "format", "regex"],
)
def test_text(benchmark, parse):
    result = benchmark(parse, "7|Rome")
    assert result["city"] == "Rome"


@pytest.mark.parametrize(
    "validate", [Native.model_validate_json, row_adapter.validate_json], ids=["Native", "Row"]
)
def test_document(benchmark, validate):
    assert benchmark(validate, DOCUMENT, strict=True).city == "Rome"


def test_nested(benchmark):
    raw = '{"day":"2025-01-01","rows":[' + DOCUMENT + ',"7|Rome"]}'
    validate = TypeAdapter(Annotated[Nested, Json()]).validate_json
    assert len(benchmark(validate, raw, strict=True).rows) == 2


def test_mixed_batch(benchmark):
    validate = TypeAdapter(list[Row]).validate_python
    records = [DOCUMENT, "7|Rome", {"id": 7, "city": "Rome"}] * 10
    assert len(benchmark(validate, records)) == 30


@pytest.mark.parametrize(
    "target", [Annotated[Record, Json()], Annotated[dict[str, Any], Json()]], ids=["model", "field"]
)
def test_large_mapping(benchmark, target):
    validate = TypeAdapter(target).validate_json
    rows = [{"amount": i, "name": "Ada", "tags": ["a", "b"]} for i in range(1000)]
    raw = json.dumps({"data": {"rows": rows}})
    result = benchmark(validate, raw)
    data = result.data if isinstance(result, Record) else result["data"]
    assert data["rows"] == rows
    # Separate the allocation sample from the timed calls.
    if not tracemalloc.is_tracing():
        tracemalloc.start()
        try:
            validate(raw)
            benchmark.extra_info["peak_python_bytes"] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()


def test_invalid_field(benchmark):
    def reject():
        try:
            row_adapter.validate_python('{"id":"bad","city":"Rome"}')
        except ValidationError as exc:
            return exc.errors()[0]["loc"]
        raise AssertionError("Invalid JSON field was accepted")

    assert benchmark(reject) == ("id",)
