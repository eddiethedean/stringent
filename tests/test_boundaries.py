"""Equivalence across extraction, native validation, parser chains and JSON documents."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Annotated, Any

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import (
    BaseModel,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from pydantic import Json as Encoded

from stringent import Format, Json, ParseConversionError, ParseMismatch, Parser

pattern = Json() | Format("id={id}")


class Native(BaseModel):
    id: int


Parsed = Annotated[Native, pattern]
captured = TypeAdapter(Parsed)
batch = TypeAdapter(list[Parsed])


def outcome(validate: Any, value: Any, strict: bool) -> Any:
    try:
        return validate(value, strict=strict).model_dump()
    except ValidationError as exc:
        return exc.errors(include_url=False)


@given(st.one_of(st.integers(), st.booleans(), st.text(), st.none()), st.booleans())
def test_extraction_matches_python_validation(value: Any, strict: bool) -> None:
    text = json.dumps({"id": value})
    expected = outcome(Native.model_validate, pattern.parse(text), strict)
    assert outcome(captured.validate_python, text, strict) == expected
    assert outcome(captured.validate_json, json.dumps(text), strict) == expected


@given(st.one_of(st.dates().map(date.isoformat), st.text(), st.none()), st.booleans())
def test_structured_input_matches_native_json(value: Any, strict: bool) -> None:
    raw = json.dumps({"day": value, "point": [1, 2]})
    expected = outcome(Event.model_validate_json, raw, strict)
    assert outcome(event_adapter.validate_json, raw, strict) == expected


class Event(BaseModel):
    day: date
    point: tuple[int, int]


ParsedEvent = Annotated[Event, Json()]
event_adapter = TypeAdapter(ParsedEvent)


@given(st.one_of(st.integers(), st.text()), st.booleans())
def test_nested_validation_matches_standalone(value: Any, encoded: bool) -> None:
    text = json.dumps({"id": value}) if encoded else f"id={value}"
    try:
        expected = captured.validate_python(text)
    except ValidationError as exc:
        with pytest.raises(ValidationError) as caught:
            batch.validate_json(json.dumps([{"id": 1}, text]))
        assert caught.value.errors() == [{**e, "loc": (1, *e["loc"])} for e in exc.errors()]
    else:
        assert batch.validate_json(json.dumps([text])) == [expected]


@given(
    st.one_of(
        st.text(),
        st.integers().map(lambda n: f"id={n}"),
        st.dictionaries(st.text(), st.integers()).map(json.dumps),
    )
)
@example("\x00")
def test_ordered_chain_matches_explicit_selection(text: str) -> None:
    fallback = Format("{raw}")
    for parser in (Json(), Format("id={id}"), fallback):
        try:
            expected = parser.parse(text)
        except ParseMismatch:
            continue
        except ParseConversionError:
            with pytest.raises(ParseConversionError):
                (pattern | fallback).parse(text)
            return
        assert (pattern | fallback).parse(text) == expected
        return
    with pytest.raises(ParseMismatch):
        (pattern | fallback).parse(text)


def test_native_encoded_field_and_mixed_records() -> None:
    class Request(BaseModel):
        event: Encoded[Event]
        rows: list[Parsed]

    request_adapter = TypeAdapter(Annotated[Request, Json()])

    obj = {"event": '{"day":"2025-01-01","point":[1,2]}', "rows": ['{"id":42}', {"id": 7}]}
    for request in (
        request_adapter.validate_python(json.dumps(obj), strict=True),
        request_adapter.validate_json(json.dumps(obj), strict=True),
    ):
        assert request.event == Event(day=date(2025, 1, 1), point=(1, 2))
        assert request.rows == [Native(id=42), Native(id=7)]


def test_invalid_decoded_field_never_retries_text() -> None:
    class Person(BaseModel):
        name: str
        age: int = 0

    person_adapter = TypeAdapter(Annotated[Person, Json() | Format("{name}")])

    with pytest.raises(ValidationError) as exc:
        person_adapter.validate_json(json.dumps('{"name":"Ada","age":"bad"}'))
    assert exc.value.errors()[0]["loc"] == ("age",)


def test_nested_validation_context_and_call_count() -> None:
    calls = []
    context = {"request": 1}

    class Counting(Parser):
        def _parse(self, value: str) -> dict[str, int]:
            calls.append(value)
            return {"id": int(value)}

    class Child(BaseModel):
        id: int

        @field_validator("id")
        @classmethod
        def check(cls, value: int, info: Any) -> int:
            assert info.context is context
            return value

    class Parent(BaseModel):
        child: Annotated[Child, Counting()]

    parent_adapter = TypeAdapter(Annotated[Parent, Json()])

    assert parent_adapter.validate_json(json.dumps('{"child":"7"}'), context=context).child.id == 7
    assert calls == ["7"]


def test_concurrent_extraction_and_error_cleanup() -> None:
    raw = '{"day":"2024-01-01","point":[1,2]}'

    def validate(i: int) -> date:
        if i % 2:
            with pytest.raises(ValidationError):
                event_adapter.validate_json(json.dumps(raw), strict=True)
        return event_adapter.validate_json(raw, strict=True).day

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(validate, range(50))) == [date(2024, 1, 1)] * 50


def test_json_field_starts_its_own_document_inside_extraction() -> None:
    class Feed(BaseModel):
        event: Encoded[ParsedEvent]

    feed_adapter = TypeAdapter(Annotated[Feed, Json()])

    encoded = json.dumps({"event": '{"day":"2025-01-01","point":[1,2]}'})
    expected = Event(day=date(2025, 1, 1), point=(1, 2))
    assert feed_adapter.validate_python(json.loads(encoded), strict=True).event == expected
    assert feed_adapter.validate_python(encoded, strict=True).event == expected
    assert feed_adapter.validate_json(json.dumps(encoded), strict=True).event == expected


def test_nested_extracted_dates_use_python_rules() -> None:
    class Envelope(BaseModel):
        event: Annotated[Event, Json()]

    envelope_adapter = TypeAdapter(Annotated[Envelope, Json()])

    raw = '{"event":{"day":"2025-01-01","point":[1,2]}}'
    assert envelope_adapter.validate_json(raw, strict=True).event.day == date(2025, 1, 1)
    with pytest.raises(ValidationError) as error:
        envelope_adapter.validate_json(json.dumps(raw), strict=True)
    assert [(e["loc"], e["type"]) for e in error.value.errors()] == [
        (("event", "day"), "date_type"),
        (("event", "point"), "tuple_type"),
    ]


@pytest.mark.parametrize("strict", [False, True])
def test_json_union_scores_all_structured_fields(strict: bool) -> None:
    from pydantic import Tag

    class Basic(BaseModel):
        id: int

    class Dated(Basic):
        day: date

    raw = '{"id":7,"day":"2025-01-01"}'
    expected = TypeAdapter(Basic | Dated).validate_json(raw, strict=strict)
    assert isinstance(expected, Dated)
    target: Any
    for target in (
        Basic | Annotated[Dated, Format("{id}|{day}")],
        Annotated[Basic, Format("{id}"), Tag("basic")]
        | Annotated[Dated, Format("{id}|{day}"), Tag("dated")],
    ):
        assert TypeAdapter(target).validate_json(raw, strict=strict) == expected


def test_json_string_cannot_bypass_instance_check() -> None:
    from pydantic import InstanceOf

    class Record(BaseModel):
        value: InstanceOf[int]

    adapter = TypeAdapter(Annotated[Record, Format("{value}")])
    assert adapter.validate_json('{"value":"7"}') == Record(value=7)
    with pytest.raises(ValidationError) as caught:
        adapter.validate_json('"7"')
    assert caught.value.errors()[0]["type"] == "is_instance_of"
    assert caught.value.errors()[0]["loc"] == ("value",)


def test_json_string_enters_python_validation_once_with_context() -> None:
    from pydantic import BeforeValidator, Field

    calls = []
    context = {"tenant": "test"}

    class Item(BaseModel):
        id: int = Field(strict=True)

        @field_validator("id", mode="before")
        @classmethod
        def observe(cls, value: Any, info: Any) -> Any:
            calls.append((info.mode, info.context))
            return value

    adapter = TypeAdapter(
        Annotated[Item, BeforeValidator(lambda d: {"id": d["code"]}), Format("{code}")]
    )
    with pytest.raises(ValidationError):
        adapter.validate_json('"7"', context=context)
    assert adapter.validate_json('"7"', strict=False, context=context).id == 7
    assert adapter.validate_json('{"code":7}', context=context).id == 7
    assert calls == [("python", context), ("python", context), ("json", context)]


def test_custom_schema_and_nested_references_use_python_branch() -> None:
    from pydantic import GetPydanticSchema
    from pydantic_core import core_schema

    class Record(BaseModel):
        id: Annotated[
            int,
            GetPydanticSchema(
                lambda t, h: core_schema.json_or_python_schema(
                    json_schema=core_schema.int_schema(),
                    python_schema=core_schema.no_info_after_validator_function(
                        lambda n: n + 1, h(t)
                    ),
                )
            ),
        ]

    adapter = TypeAdapter(Annotated[dict[str, Record], Json()])
    raw = '{"row":{"id":2}}'
    assert adapter.validate_json(raw)["row"].id == 2
    assert adapter.validate_json(json.dumps(raw))["row"].id == 3


def test_json_string_preserves_model_config_and_nested_field_names() -> None:
    from pydantic import ConfigDict, Field

    class Entry(BaseModel):
        model_config = ConfigDict(extra="forbid", validate_by_name=True)
        day: date = Field(alias="when")

    class Packet(BaseModel):
        metadata: Entry

    adapter = TypeAdapter(Annotated[Packet, Json()])
    raw = {"metadata": {"day": "2025-01-01"}}
    assert adapter.validate_json(json.dumps(json.dumps(raw))).metadata.day == date(2025, 1, 1)
    raw["metadata"]["unexpected"] = "extra"
    with pytest.raises(ValidationError) as caught:
        adapter.validate_json(json.dumps(json.dumps(raw)))
    assert caught.value.errors()[0]["loc"] == ("metadata", "unexpected")
    assert caught.value.errors()[0]["type"] == "extra_forbidden"


def test_json_text_scores_all_captured_union_fields() -> None:
    from pydantic import Tag

    class Full(Native):
        name: str

    fmt = Format("{id:d}|{name}")
    branches = Annotated[Native, fmt, Tag("short")] | Annotated[Full, fmt, Tag("full")]
    target: Any
    for target in (branches, Annotated[Native | Full, fmt]):
        adapter: TypeAdapter[Any] = TypeAdapter(target)
        expected = Full(id=7, name="Ada")
        assert adapter.validate_python("7|Ada") == expected
        assert adapter.validate_json('"7|Ada"') == expected
        assert adapter.validate_json('{"id":7,"name":"Ada"}') == expected


def test_json_outer_validator_preserves_native_payload_and_model_identity() -> None:
    from pydantic import BeforeValidator

    class Row(BaseModel):
        day: date
        payload: Any
        count: int

        @field_validator("count")
        @classmethod
        def increment(cls, value: int) -> int:
            return value + 1

    day = date(2024, 1, 1)
    fmt = Format("{day}")
    enrich = BeforeValidator(lambda d: dict(d, payload=[day]))
    adapter = TypeAdapter(Annotated[Row, fmt, enrich])
    row = adapter.validate_json('{"day":"2024-01-01","count":1}')
    assert row.payload[0] is day
    existing = TypeAdapter(Annotated[Row, fmt, BeforeValidator(lambda _: row)])
    assert existing.validate_json("{}") is row
    assert row.count == 2


def test_shared_parser_scores_overlapping_models_with_dates() -> None:
    class Dated(Native):
        day: date

    adapter = TypeAdapter(Annotated[Native | Dated, Format("{id:d}|{day}")])
    expected = Dated(id=7, day=date(2025, 1, 1))
    assert adapter.validate_python("7|2025-01-01") == expected
    assert adapter.validate_json('"7|2025-01-01"') == expected
    assert adapter.validate_json('{"id":7,"day":"2025-01-01"}') == expected


@pytest.mark.parametrize("kind", ["cycle", "shared", "deep"])
def test_native_containers_bypass_json_encoding(kind: str) -> None:
    from pydantic import BeforeValidator

    class Row(BaseModel):
        day: date
        data: Any

    data: list[Any] = []
    if kind == "cycle":
        data.append(data)
    elif kind == "shared":
        child: dict[str, Any] = {}
        data.extend([child, child])
    else:
        for _ in range(550):
            data = [data]

    enrich = BeforeValidator(lambda obj: dict(obj, data=data))
    adapter = TypeAdapter(Annotated[Row, Format("{day}"), enrich])
    row = adapter.validate_json('{"day":"2025-01-01"}')
    assert row.data is data
    assert row.day == date(2025, 1, 1)
