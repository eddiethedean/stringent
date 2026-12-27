"""Consumer regressions for parser schema construction and JSON validation."""

from collections import deque
from collections.abc import Sequence
from datetime import date, datetime
from typing import Annotated, Any, Generic, Self, TypeVar

import pytest
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    TypeAdapter,
    ValidationError,
    field_serializer,
    field_validator,
    model_validator,
)
from typing_extensions import TypeAliasType

from stringent import Format, Json, ParseConfigError, Parser


def test_repeated_model_use_preserves_original_schema() -> None:
    class Row(BaseModel):
        ids: list[int]

    original = Row.model_json_schema()
    output = Row.model_json_schema(mode="serialization")
    assert original["properties"]["ids"]["type"] == "array"
    for _ in range(100):
        adapter = TypeAdapter(list[Annotated[Row, Json()]])
        assert adapter.validate_json('[{"ids":[1]}]')[0].ids == [1]
    assert Row.model_json_schema() == original
    assert Row.model_json_schema(mode="serialization") == output

    class Wrapper(BaseModel):
        row: Row

    assert Wrapper.model_json_schema()["$defs"]["Row"] == original
    assert {"type": "string"} in TypeAdapter(Annotated[Row, Json()]).json_schema()["anyOf"]


def test_parser_on_model_and_field_publish_both_input_shapes() -> None:
    class Child(BaseModel):
        id: int

    class Parent(BaseModel):
        child: Annotated[Child, Format("id={id}")]

    parent_adapter = TypeAdapter(Annotated[Parent, Json()])

    assert parent_adapter.validate_json('{"child":"id=42"}').child.id == 42
    assert parent_adapter.validate_python({"child": {"id": 42}}).child.id == 42
    schema = parent_adapter.json_schema()["$defs"]["Parent"]["properties"]["child"]
    assert {"type": "string"} in schema["anyOf"]
    assert "anyOf" not in parent_adapter.json_schema(mode="serialization")["properties"]["child"]


def test_after_validator_schema_contains_concrete_fields() -> None:
    class User(BaseModel):
        name: str

        @model_validator(mode="after")
        def check(self) -> Self:
            return self

    schema = TypeAdapter(Annotated[User, Format("{name}")]).json_schema()
    assert schema["$defs"]["User"]["properties"]["name"]["type"] == "string"
    assert {"type": "string"} in schema["anyOf"]
    assert (
        TypeAdapter(Annotated[User, Format("{name}")]).json_schema(mode="serialization")["type"]
        == "object"
    )


def test_annotated_json_preserves_typed_captures_before_validation() -> None:
    class Event(BaseModel):
        ts: Any

    class Text(BaseModel):
        ts: str

    adapter = TypeAdapter(Annotated[Event, Format("{ts:ti}")])
    assert adapter.validate_json('"2024-01-01"').ts == datetime(2024, 1, 1)
    strict = TypeAdapter(Annotated[Text, Format("{ts:ti}")])
    with pytest.raises(ValidationError) as error:
        strict.validate_json('"2024-01-01"', strict=True)
    assert error.value.errors()[0]["type"] == "string_type"
    assert error.value.errors()[0]["loc"] == ("ts",)


def test_custom_parser_returns_arbitrary_python_object_once() -> None:
    class Token:
        pass

    token = Token()
    calls = []

    class Custom(Parser):
        def _parse(self, value: str) -> dict[str, Token]:
            calls.append(value)
            return {"payload": token}

    class Record(BaseModel):
        model_config = ConfigDict(arbitrary_types_allowed=True)
        payload: Token

    adapter = TypeAdapter(Annotated[Record, Custom()])
    assert adapter.validate_json('"value"').payload is token
    assert calls == ["value"]


@pytest.mark.parametrize(
    "target",
    [
        Sequence[int],
        deque[str],
        RootModel[int],
        Sequence[int] | None,
        deque[int] | None,
        RootModel[Sequence[int]],
        TypeAliasType("Numbers", Sequence[int]),
        Sequence[int] | str,
    ],
)
def test_wrapped_incompatible_targets_rejected(target: Any) -> None:
    with pytest.raises(ParseConfigError, match="dictionary"):
        TypeAdapter(Annotated[target, Format("{n}")])


def test_root_mapping_accepts_parser() -> None:
    assert TypeAdapter(Annotated[RootModel[dict[str, int]], Format("{n}")]).validate_python(
        "5"
    ).root == {"n": 5}


def test_whole_model_keeps_nested_custom_values_and_paths() -> None:
    stamp = datetime(2024, 1, 1)

    class Custom(Parser):
        def _parse(self, value: str) -> dict[str, Any]:
            return {"items": [{"stamp": stamp}]}

    class Record(BaseModel):
        items: list[dict[str, Any]]

    record_adapter = TypeAdapter(Annotated[Record, Custom()])

    assert record_adapter.validate_json('"event"').items[0]["stamp"] is stamp
    with pytest.raises(ValidationError) as caught:
        record_adapter.validate_json('{"items":[false]}')
    assert caught.value.errors()[0]["loc"] == ("items", 0)


def test_nested_annotated_field_preserves_extracted_datetime() -> None:
    class Child(BaseModel):
        ts: Any

    class Text(BaseModel):
        ts: str

    class Parent(BaseModel):
        child: Annotated[Child, Json()]

    parent_adapter = TypeAdapter(Annotated[Parent, Format("{child[ts]:ti}")])

    class StrictParent(BaseModel):
        child: Annotated[Text, Json()]

    strict_parent_adapter = TypeAdapter(Annotated[StrictParent, Format("{child[ts]:ti}")])

    assert parent_adapter.validate_json('"2024-01-01"').child.ts == datetime(2024, 1, 1)
    with pytest.raises(ValidationError) as error:
        strict_parent_adapter.validate_json('"2024-01-01"', strict=True)
    assert error.value.errors()[0]["loc"] == ("child", "ts")
    assert error.value.errors()[0]["type"] == "string_type"


def test_strict_dates_follow_input_origin() -> None:
    class Plain(BaseModel):
        day: date

    class Parsed(BaseModel):
        day: date

    for adapter in (
        TypeAdapter(Annotated[Parsed, Json() | Format("{day}")]),
        TypeAdapter(Annotated[Plain, Format("{day}")]),
    ):
        with pytest.raises(ValidationError) as caught:
            adapter.validate_json('"2024-01-01"', strict=True)
        assert caught.value.errors()[0]["type"] == "date_type"
        assert adapter.validate_json('{"day":"2024-01-01"}', strict=True).day == date(2024, 1, 1)


@pytest.mark.parametrize("depth", [250, 550])
def test_deep_extracted_dictionary_is_not_reencoded(depth: int) -> None:
    class Deep(Parser):
        def _parse(self, value: str) -> dict[str, Any]:
            child: Any = 0
            for _ in range(depth):
                child = [child]
            return {"data": {"child": child}}

    class Record(BaseModel):
        data: dict[str, Any]

    record_adapter = TypeAdapter(Annotated[Record, Deep()])

    value = record_adapter.validate_json('"deep"').data["child"]
    for _ in range(depth):
        value = value[0]
    assert value == 0


def test_annotated_schema_with_field_validator() -> None:
    class Child(BaseModel):
        id: int

    class Parent(BaseModel):
        child: Annotated[Child, Format("id={id}")]

        @field_validator("child", mode="before")
        @classmethod
        def normalize(cls, value: Any) -> Any:
            return value.strip() if isinstance(value, str) else value

        @field_validator("child")
        @classmethod
        def check(cls, value: Child) -> Child:
            return value

    parent_adapter = TypeAdapter(Annotated[Parent, Json()])

    assert parent_adapter.validate_json('{"child":" id=42 "}').child.id == 42
    schema = parent_adapter.json_schema()["$defs"]["Parent"]["properties"]["child"]
    assert {"type": "string"} in schema["anyOf"]
    assert "anyOf" not in parent_adapter.json_schema(mode="serialization")["properties"]["child"]


def test_unconstrained_json_mappings_avoid_reserialization(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_encoding(value: Any) -> bytes:
        pytest.fail("An unconstrained dictionary should pass through without encoding")

    monkeypatch.setattr("stringent._pydantic.to_json", unexpected_encoding)

    class Record(BaseModel):
        data: dict[str, Any]

    record_adapter = TypeAdapter(Annotated[Record, Json()])

    adapter = TypeAdapter(Annotated[dict[str, Any], Json()])
    raw = '{"data":{"items":[1,2]}}'
    assert record_adapter.validate_json(raw).data == adapter.validate_json(raw)["data"]


T = TypeVar("T")


class Pair(BaseModel, Generic[T]):
    left: T
    right: T


def test_generic_models_preserve_parser_and_specialized_types() -> None:
    assert TypeAdapter(Annotated[Pair[int], Format("{left}|{right}")]).validate_python(
        "1|2"
    ) == Pair[int](left=1, right=2)
    assert TypeAdapter(Annotated[Pair[str], Format("{left}|{right}")]).validate_json(
        '"1|2"'
    ) == Pair[str](left="1", right="2")
    assert Pair[int].model_json_schema()["properties"]["left"]["type"] == "integer"


def test_alias_metadata_and_custom_serializer() -> None:
    class Packet(BaseModel):
        day: date = Field(alias="when", description="Start date", examples=["2025-01-01"])

        @field_serializer("day")
        def as_ordinal(self, value: date) -> int:
            return value.toordinal()

    packet_adapter = TypeAdapter(Annotated[Packet, Format("{when}")])

    item = packet_adapter.validate_json('{"when":"2025-01-01"}', strict=True)
    assert item.model_dump(by_alias=True) == {"when": date(2025, 1, 1).toordinal()}
    field = packet_adapter.json_schema()["$defs"]["Packet"]["properties"]["when"]
    assert field["description"] == "Start date"
    assert field["examples"] == ["2025-01-01"]
    assert field["format"] == "date"
    assert (
        packet_adapter.json_schema(mode="serialization")["properties"]["when"]["type"] == "integer"
    )


def test_simple_model_and_containers_skip_json_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_encoding(value: Any) -> bytes:
        pytest.fail("Simple structured fields can be validated directly")

    monkeypatch.setattr("stringent._pydantic.to_json", unexpected_encoding)

    class Counts(BaseModel):
        rows: list[dict[str, int]]

    pattern = Format("{rows}")
    adapter = TypeAdapter(Annotated[Counts, pattern])
    assert adapter.validate_json('{"rows":[{"n":7}]}', strict=True).rows == [{"n": 7}]
    with pytest.raises(ValidationError) as error:
        adapter.validate_json('{"rows":[{"n":"7"}]}', strict=True)
    assert error.value.errors()[0]["loc"] == ("rows", 0, "n")


def test_custom_schema_controls_mapping_input_even_for_scalar_aliases() -> None:
    from pydantic import GetPydanticSchema
    from pydantic_core import core_schema

    def build(lax: core_schema.CoreSchema) -> GetPydanticSchema:
        return GetPydanticSchema(
            lambda source, handler: core_schema.lax_or_strict_schema(lax, handler(source))
        )

    accepted = TypeAliasType(
        "accepted",
        Annotated[
            int,
            build(
                core_schema.no_info_before_validator_function(
                    lambda data: data["id"], core_schema.int_schema()
                )
            ),
        ],
    )
    adapter: TypeAdapter[int] = TypeAdapter(Annotated[accepted, Format("id={id}")])
    assert adapter.validate_python("id=7") == 7
    with pytest.raises(ValidationError):
        adapter.validate_python("id=7", strict=True)
    with pytest.raises(ParseConfigError):
        TypeAdapter(Annotated[int, build(core_schema.float_schema()), Format("id={id}")])


def test_scalar_wrappers_cannot_accept_a_capture_dictionary() -> None:
    from enum import StrEnum
    from pathlib import Path

    from pydantic import FilePath, HttpUrl, InstanceOf, IPvAnyAddress, SecretStr

    class Choice(StrEnum):
        YES = "yes"

    target: Any
    for target in (
        Choice,
        RootModel[Choice],
        SecretStr,
        RootModel[SecretStr],
        type[int],
        HttpUrl,
        Path,
        FilePath,
        InstanceOf[int],
        IPvAnyAddress,
    ):
        with pytest.raises(ParseConfigError, match="dictionary"):
            TypeAdapter(Annotated[target, Format("{value}")])

    assert TypeAdapter(Annotated[InstanceOf[dict], Format("{value}")]).validate_python("ok") == {
        "value": "ok"
    }
