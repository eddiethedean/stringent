"""Regression coverage for the 0.4 public interface."""

from dataclasses import FrozenInstanceError
from typing import Annotated, Any, ClassVar

import pytest
from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
)

import stringent
from stringent import (
    Chain,
    Format,
    Json,
    ParsableModel,
    ParseConfigError,
    ParseLimitError,
    ParseMismatch,
    Parser,
    Pattern,
    PatternSyntaxError,
    Regex,
    StringentError,
)


class Person(BaseModel):
    name: str
    age: int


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


class Item(ParsableModel):
    parser = Json() | Format("id={id}")
    id: int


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
    Checked.parse("id=4", context=context)
    Checked.try_parse("id=5", context=context).unwrap()
    assert seen == [context] * 3


def test_model_parser_exposes_both_representations() -> None:
    schema = Item.model_json_schema()
    assert {s["type"] for s in schema["anyOf"]} == {"object", "string"}
    assert Item.model_json_schema(mode="serialization")["type"] == "object"
    for text in ("id=7", '{"id":7}'):
        expected = Item(id=7)
        assert Item.parse(text) == Item.model_validate(text) == expected
        assert TypeAdapter(list[Item]).validate_python([text]) == [expected]
        assert Item.try_validate(text).unwrap() == Item.try_parse(text).unwrap() == expected
    assert not Item.try_parse("id=7", strict=True).ok
    assert Item.parse("id=7", strict=True, parser=Format("id={id:d}")).id == 7


def test_validation_failure_cannot_select_another_parser() -> None:
    class Name(ParsableModel):
        parser = Json() | Format("{name}")
        name: str

    class Record(ParsableModel):
        person: Name

    payload = '{"name":[]}'
    with pytest.raises(ValidationError):
        Name.parse(payload)
    result = Record.try_validate({"person": payload})
    assert result.errors[0].field == "person.name"
    assert result.errors[0].type == "string_type"
    assert result.value is None


def test_metadata_precedes_model_parser_without_implicit_fallback() -> None:
    class Explicit(BaseModel):
        item: Annotated[Item, Format("override={id}")]

    assert Explicit.model_validate({"item": "override=4"}).item.id == 4
    with pytest.raises(ValidationError) as caught:
        Explicit.model_validate({"item": "id=4"})
    assert caught.value.errors()[0]["type"] == "parse_mismatch"


def test_recovery_is_consistent_across_representations() -> None:
    class Row(ParsableModel):
        parser = Json() | Format("{name}:{id}")
        name: str
        id: int

    result = Row.try_validate({"name": "A", "id": "bad"})
    assert result == Row.try_validate('{"name":"A","id":"bad"}') == Row.try_parse("A:bad")
    assert result.partial == {"name": "A"}
    assert result.errors[0].input == "bad"
    assert not result.ok
    with pytest.raises(StringentError):
        result.unwrap()
    success = Row.try_parse("A:3")
    assert success.ok and success.value == Row(name="A", id=3)
    assert success.errors == () and success.partial == {}


def test_regex_does_not_discard_a_suffix() -> None:
    first = Regex(r"(?P<id>\d+)")
    with pytest.raises(ParseMismatch):
        first.parse("42:Alice")
    assert (first | Format("{id}:{name}")).parse("42:Alice") == {"id": "42", "name": "Alice"}


def test_parser_definitions_and_class_constants() -> None:
    class Record(ParsableModel):
        CODE: ClassVar[Pattern] = Format("{code}")

    assert Record.CODE.parse("x") == {"code": "x"}
    parts = [Json(), Format("{code}")]
    chain = Chain(parts)
    parts.clear()
    assert len(chain.patterns) == 2
    assert not hasattr(Json(), "__dict__")
    for parser in (chain.patterns[1], chain, Regex("(?P<code>.+)")):
        assert isinstance(parser, Parser)
        with pytest.raises(FrozenInstanceError):
            setattr(parser, "patterns" if parser is chain else "pattern", None)


def test_parser_syntax_and_configuration_errors() -> None:
    with pytest.raises(PatternSyntaxError):
        Format("{")
    with pytest.raises(PatternSyntaxError):
        Regex("no named groups")
    with pytest.raises(ParseConfigError):

        class Invalid(ParsableModel):
            parser = "id={id}"  # type: ignore[assignment]


@pytest.mark.parametrize(
    "error", [ValueError, ParseLimitError, ParseConfigError, PatternSyntaxError]
)
def test_only_mismatches_advance_a_chain(error: type[Exception]) -> None:
    class Custom(Pattern):
        def parse(self, value: str) -> dict[str, Any]:
            raise error("stop")

    with pytest.raises(error, match="stop"):
        (Custom() | Format("{name}")).parse("test")


def test_limits_abort_validation_even_in_unions() -> None:
    class Limited(Pattern):
        def parse(self, value: str) -> dict[str, Any]:
            raise ParseLimitError("exhausted")

    class Row(ParsableModel):
        data: Annotated[dict[str, str] | str, Limited()]

    with pytest.raises(ParseLimitError):
        Row.model_validate({"data": "text"})
    assert Row.try_validate({"data": "text"}).errors[0].type == "parse_limit"


def test_removed_surface() -> None:
    for name in (
        "parse",
        "parse_json",
        "parse_regex",
        "ParseConfig",
        "JsonParsableModel",
        "ParsePattern",
    ):
        assert not hasattr(stringent, name)
    for name in ("parse_with_recovery", "model_validate_with_recovery", "parse_json", "from_json"):
        assert not hasattr(Item, name)


def test_parser_defaults_are_rejected_without_removing_constants() -> None:
    with pytest.raises(ParseConfigError, match="Annotated"):

        class InvalidDefault(ParsableModel):
            item: Item = Format("{id}")  # type: ignore[assignment]

    with pytest.raises(ParseConfigError):
        Item.parse("id=4", parser="id={id}")  # type: ignore[arg-type]


def test_recovery_excludes_ignored_keys_and_unselected_aliases() -> None:
    class Row(ParsableModel):
        name: str
        age: int = Field(alias="years")

    result = Row.try_validate({"name": "Ada", "age": "bad", "other": 42})
    assert result.partial == {"name": "Ada"}
    assert result.errors[0].field == "years"
