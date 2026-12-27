"""Pydantic field metadata, validation and schema generation."""

import json
from datetime import date, datetime
from typing import Annotated, Any, Literal, assert_type
from uuid import UUID

import pytest
from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from typing_extensions import TypeAliasType

from stringent import Format, Json, ParsableModel, ParseConfigError
from tests.sample_models import Item


class Person(BaseModel):
    name: str
    age: int


def test_scalar_targets_fail_at_schema_construction() -> None:
    with pytest.raises(ParseConfigError, match="dictionary"):
        TypeAdapter(Annotated[int, Format("value={value}")])
    with pytest.raises(ParseConfigError, match="dictionary"):
        TypeAdapter(Annotated[int | str | None, Json()])
    with pytest.raises(ParseConfigError, match="dictionary"):

        class Invalid(BaseModel):
            value: Annotated[str, Format("value={value}")]


def test_scalar_validator_can_consume_extracted_dictionary() -> None:
    def unwrap(value: Any) -> Any:
        return value["value"] if isinstance(value, dict) else value

    parsed = Annotated[int, BeforeValidator(unwrap), Format("value={value}")]
    adapter: TypeAdapter[int] = TypeAdapter(parsed)
    assert adapter.validate_python("value=42") == 42
    assert adapter.validate_python(7) == 7
    assert {"type": "string"} in adapter.json_schema()["anyOf"]
    assert adapter.json_schema(mode="serialization")["type"] == "integer"


ParsedPerson = Annotated[Person, Json() | Format("{name} | {age}")]


class Team(BaseModel):
    members: list[ParsedPerson] = Field(
        validation_alias=AliasChoices("users", AliasPath("team", "people"))
    )


@pytest.mark.parametrize("wrapped", [False, True])
def test_native_metadata_and_aliases(wrapped: bool) -> None:
    people = ["Ada | 32", '{"name":"Lin","age":28}', {"name": "Jo", "age": 39}]
    data = {"team": {"people": people}} if wrapped else {"users": people}
    team = Team.model_validate(data)
    adapter: TypeAdapter[list[ParsedPerson]] = TypeAdapter(list[ParsedPerson])
    assert team.members == adapter.validate_python(people)
    assert [member.age for member in team.members] == [32, 28, 39]
    assert team.model_dump()["members"][0] == {"name": "Ada", "age": 32}
    assert people[0] == "Ada | 32"
    assert TypeAdapter(ParsedPerson).validate_json('"Ada | 32"') == team.members[0]


def test_input_schema_is_distinct_from_output() -> None:
    schema = Team.model_json_schema()
    items = schema["properties"]["users"]["items"]
    assert {"type": "string"} in items["anyOf"]
    assert schema["$defs"]["Person"]["type"] == "object"
    output = Team.model_json_schema(mode="serialization")
    assert "anyOf" not in output["properties"]["members"]["items"]
    assert "anyOf" not in Person.model_json_schema()


class Box(BaseModel):
    item: Item


@pytest.mark.parametrize("data", [{"id": "7"}, "id=7", '{"id":"7"}'])
def test_nested_strict_validation(data: object) -> None:
    with pytest.raises(ValidationError) as caught:
        Box.model_validate({"item": data}, strict=True)
    assert caught.value.errors()[0]["loc"] == ("item", "id")
    assert Box.model_validate({"item": data}).item.id == 7


def test_context_and_single_validation() -> None:
    seen = []

    class Checked(Item):
        @field_validator("id")
        @classmethod
        def check(cls, value: int, info: Any) -> int:
            seen.append(info.context)
            return value

    class Container(BaseModel):
        items: list[Checked]

    context = {"scope": "private"}
    Container.model_validate({"items": ["id=3"]}, context=context)
    Checked.model_validate("id=4", context=context)
    TypeAdapter(Checked).validate_python("id=5", context=context)
    assert seen == [context] * 3


def test_model_parser_exposes_both_representations() -> None:
    schema = Item.model_json_schema()
    assert {s["type"] for s in schema["anyOf"]} == {"object", "string"}
    assert Item.model_json_schema(mode="serialization")["type"] == "object"
    for text in ("id=7", '{"id":7}'):
        expected = Item(id=7)
        assert Item.model_validate(text) == expected
        assert TypeAdapter(list[Item]).validate_python([text]) == [expected]
    with pytest.raises(ValidationError) as caught:
        Item.model_validate("id=7", strict=True)
    assert caught.value.errors()[0]["type"] == "int_type"
    assert Item.model_validate(Format("id={id:d}").parse("id=7"), strict=True).id == 7


def test_validation_failure_cannot_select_another_parser() -> None:
    class Name(ParsableModel):
        parser = Json() | Format("{name}")
        name: str

    class Record(ParsableModel):
        person: Name

    payload = '{"name":[]}'
    with pytest.raises(ValidationError):
        Name.model_validate(payload)
    with pytest.raises(ValidationError) as caught:
        Record.model_validate({"person": payload})
    error = caught.value.errors()[0]
    assert error["loc"] == ("person", "name")
    assert error["type"] == "string_type"


def test_metadata_precedes_model_parser_without_implicit_fallback() -> None:
    class Explicit(BaseModel):
        item: Annotated[Item, Format("override={id}")]

    assert Explicit.model_validate({"item": "override=4"}).item.id == 4
    with pytest.raises(ValidationError) as caught:
        Explicit.model_validate({"item": "id=4"})
    assert caught.value.errors()[0]["type"] == "parse_mismatch"


def test_typed_pattern_field() -> None:
    class Info(BaseModel):
        age: int

    class Record(ParsableModel):
        info: Annotated[Info, Format("age={age}") | Format("{age}")]

    record = Record.model_validate({"info": "age=30"})
    assert assert_type(record.info, Info).age == 30
    assert Record.model_validate({"info": {"age": 30}}) == record


def test_recursive_model_schema_exposes_text_only_on_input() -> None:
    class Node(ParsableModel):
        parser = Json()
        name: str
        child: "Node | None" = None

    schema = Node.model_json_schema()["$defs"]["Node"]
    assert {branch["type"] for branch in schema["anyOf"]} == {"object", "string"}
    output = Node.model_json_schema(mode="serialization")["$defs"]["Node"]
    assert output["type"] == "object"
    assert "anyOf" not in output


Count = TypeAliasType("Count", int)
Payload = TypeAliasType("Payload", dict[str, int])


@pytest.mark.parametrize("target", [Count, Literal["active"], list[int], tuple[str], set[int]])
def test_reject_incompatible_alias_literal_and_collection_targets(target: Any) -> None:
    with pytest.raises(ParseConfigError, match="dictionary"):
        TypeAdapter(Annotated[target, Format("{value}")])


def test_mapping_alias_and_union_allow_parsed_input() -> None:
    adapter: TypeAdapter[Payload | int] = TypeAdapter(Annotated[Payload | int, Format("{value}")])
    assert adapter.validate_python("42") == {"value": 42}
    assert adapter.validate_python(42) == 42


class NativeEvent(BaseModel):
    day: date
    timestamp: datetime
    uid: UUID


class EventFields(ParsableModel):
    day: date
    timestamp: datetime
    uid: UUID


class ParsedEvent(EventFields):
    parser = Json()
    model_config = ConfigDict(validate_assignment=True)


@pytest.mark.parametrize("strict", [True, False])
def test_json_validation_matches_native_model(strict: bool) -> None:
    data = {
        "day": "2024-01-02",
        "timestamp": "2024-01-02T03:04:05Z",
        "uid": "01234567-89ab-cdef-0123-456789abcdef",
    }
    raw = json.dumps(data)
    expected = NativeEvent.model_validate_json(raw, strict=strict).model_dump()
    assert ParsedEvent.model_validate_json(raw, strict=strict).model_dump() == expected
    for adapter in (
        TypeAdapter(list[EventFields]),
        TypeAdapter(list[ParsedEvent]),
        TypeAdapter(list[Annotated[NativeEvent, Json()]]),
    ):
        assert adapter.validate_json(json.dumps([data]), strict=strict)[0].model_dump() == expected
        if strict:
            with pytest.raises(ValidationError):
                adapter.validate_python([data], strict=True)
        invalid = json.dumps([{**data, "day": "invalid"}])
        with pytest.raises(ValidationError) as native:
            TypeAdapter(list[NativeEvent]).validate_json(invalid, strict=strict)
        with pytest.raises(ValidationError) as parsed:
            adapter.validate_json(invalid, strict=strict)
        assert parsed.value.errors() == native.value.errors()

    event = ParsedEvent.model_validate_json(json.dumps(raw))
    event.day = date(2024, 2, 3)
    assert event.day == date(2024, 2, 3)
    with pytest.raises(ValidationError):
        event.day = "invalid"  # type: ignore[assignment]


def test_json_string_preserves_native_unconstrained_captures() -> None:
    class Entry(ParsableModel):
        parser = Format("{timestamp:ti}")
        timestamp: Any

    raw = '"2024-01-01"'
    adapter = TypeAdapter(Annotated[dict[str, Any], Format("{timestamp:ti}")])
    assert Entry.model_validate_json(raw).timestamp == datetime(2024, 1, 1)
    assert adapter.validate_json(raw)["timestamp"] == datetime(2024, 1, 1)
    field = Entry.model_json_schema()["anyOf"][0]["properties"]["timestamp"]
    assert "contentMediaType" not in field
