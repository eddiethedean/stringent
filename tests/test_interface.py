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
    Format,
    Json,
    ParsableModel,
    ParseConfigError,
    ParseLimitError,
    ParseMismatch,
    Parser,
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
    Checked.model_validate("id=4", context=context)
    Checked.try_validate("id=5", context=context).unwrap()
    assert seen == [context] * 3


def test_model_parser_exposes_both_representations() -> None:
    schema = Item.model_json_schema()
    assert {s["type"] for s in schema["anyOf"]} == {"object", "string"}
    assert Item.model_json_schema(mode="serialization")["type"] == "object"
    for text in ("id=7", '{"id":7}'):
        expected = Item(id=7)
        assert Item.model_validate(text) == expected
        assert TypeAdapter(list[Item]).validate_python([text]) == [expected]
        assert Item.try_validate(text).unwrap() == expected
    assert not Item.try_validate("id=7", strict=True).ok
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
    assert result == Row.try_validate('{"name":"A","id":"bad"}') == Row.try_validate("A:bad")
    assert result.partial == {"name": "A"}
    assert result.errors[0].input == "bad"
    assert not result.ok
    with pytest.raises(StringentError):
        result.unwrap()
    success = Row.try_validate("A:3")
    assert success.ok and success.value == Row(name="A", id=3)
    assert success.errors == () and success.partial == {}


def test_regex_does_not_discard_a_suffix() -> None:
    first = Regex(r"(?P<id>\d+)")
    with pytest.raises(ParseMismatch):
        first.parse("42:Alice")
    assert (first | Format("{id}:{name}")).parse("42:Alice") == {"id": "42", "name": "Alice"}


def test_parser_definitions_and_class_constants() -> None:
    class Record(ParsableModel):
        CODE: ClassVar[Parser] = Format("{code}")

    assert Record.CODE.parse("x") == {"code": "x"}
    chain = Json() | Record.CODE
    assert not hasattr(Json(), "__dict__")
    for parser in (Record.CODE, chain, Regex("(?P<code>.+)")):
        assert isinstance(parser, Parser)
        with pytest.raises(FrozenInstanceError):
            setattr(parser, "parsers" if parser is chain else "pattern", None)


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
    class Custom(Parser):
        def parse(self, value: str) -> dict[str, Any]:
            raise error("stop")

    with pytest.raises(error, match="stop"):
        (Custom() | Format("{name}")).parse("test")


def test_limits_abort_validation_even_in_unions() -> None:
    class Limited(Parser):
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
        "RegexParsePattern",
        "JsonParsePattern",
        "parse_regex",
        "ParseConfig",
        "Chain",
        "Pattern",
        "ParseErrorDetail",
        "ChainedParsePattern",
        "JsonParsableModel",
        "ParsePattern",
    ):
        assert not hasattr(stringent, name)
    for name in (
        "parse",
        "try_parse",
        "parse_with_recovery",
        "model_validate_with_recovery",
        "parse_json",
        "from_json",
    ):
        assert not hasattr(Item, name)


def test_parser_defaults_are_rejected_without_removing_constants() -> None:
    with pytest.raises(ParseConfigError, match="Annotated"):

        class InvalidDefault(ParsableModel):
            item: Item = Format("{id}")  # type: ignore[assignment]


def test_model_validation_rejects_per_call_parsers() -> None:
    options: dict[str, Any] = {"parser": Format("id={id}")}
    for method in (Item.model_validate, Item.try_validate):
        with pytest.raises(TypeError, match="parser"):
            method("id=4", **options)


def test_custom_parser_requires_one_shared_base() -> None:
    class Unrelated:
        def parse(self, value: str) -> dict[str, str]:
            return {"name": value}

    with pytest.raises(ParseConfigError, match="Parser instance"):

        class InvalidParser(ParsableModel):
            parser = Unrelated()  # type: ignore[assignment]

    with pytest.raises(TypeError):
        Json() | Unrelated()  # type: ignore[operator]


def test_recovery_excludes_ignored_keys_and_unselected_aliases() -> None:
    class Row(ParsableModel):
        name: str
        age: int = Field(alias="years")

    result = Row.try_validate({"name": "Ada", "age": "bad", "other": 42})
    assert result.partial == {"name": "Ada"}
    assert result.errors[0].field == "years"


def test_custom_parser_is_interchangeable_across_boundaries() -> None:
    class Tagged(Parser):
        def parse(self, value: str) -> dict[str, str]:
            if not value.startswith("@"):
                raise ParseMismatch("Missing @")
            return {"name": value[1:]}

    tagged = Tagged()

    class Contact(ParsableModel):
        parser = tagged
        name: str

    field = TypeAdapter(Annotated[dict[str, str], tagged])
    assert Contact.model_validate("@Ada").name == "Ada"
    assert Contact.try_validate("@Ada").unwrap().name == "Ada"
    assert (tagged | Format("user={name}")).parse("user=Ada") == tagged.parse("@Ada")
    assert (Json() | tagged).parse("@Ada") == tagged.parse("@Ada")
    assert field.validate_python("@Ada") == {"name": "Ada"}
    with pytest.raises(ValidationError) as exc:
        field.validate_python("Ada")
    assert exc.value.errors()[0]["type"] == "parse_mismatch"


def test_noncallable_parser_fails_at_configuration() -> None:
    class Broken(Parser):
        parse = None  # type: ignore[assignment]

    broken = Broken()
    with pytest.raises(ParseConfigError, match="parse must be callable"):

        class Invalid(ParsableModel):
            parser = broken

    with pytest.raises(ParseConfigError, match="parse must be callable"):
        Json() | broken
    with pytest.raises(ParseConfigError, match="parse must be callable"):
        broken | Json()
    with pytest.raises(ParseConfigError, match="parse must be callable"):
        TypeAdapter(Annotated[Person, broken])


def test_virtual_parser_registration_is_rejected() -> None:
    class External:
        def parse(self, value: str) -> dict[str, str]:
            return {"name": value}

    with pytest.raises(TypeError, match="virtual subclasses"):
        Parser.register(External)
    assert not isinstance(External(), Parser)
