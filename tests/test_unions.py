from typing import Annotated, Any

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from stringent import Format, Json, ParseLimitError, Parser
from tests.sample_models import Owner


def test_union_locations_are_stable() -> None:
    data = {"pet": "cat=bad"}
    with pytest.raises(ValidationError) as caught:
        Owner.model_validate(data)
    paths = [e["loc"] for e in caught.value.errors()]
    assert paths == [("pet", "Cat", "age"), ("pet", "Dog")]
    assert [e["type"] for e in caught.value.errors()] == ["int_parsing", "parse_mismatch"]


class Profile(BaseModel):
    name: str
    age: int
    city: str


class Pipe(Profile):
    pass


class Space(Profile):
    pass


class Document(Profile):
    pass


class Record(BaseModel):
    info: (
        Annotated[Document, Json()]
        | Annotated[Pipe, Format("{name} | {age} | {city}")]
        | Annotated[Space, Format("{name} {age} {city}")]
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"name":"Alice","age":30,"city":"NYC"}', Document),
        ("Alice | 30 | NYC", Pipe),
        ("Alice 30 NYC", Space),
        ({"name": "Alice", "age": 30, "city": "NYC"}, Document),
    ],
)
def test_union_selection(raw: object, expected: type[Profile]) -> None:
    assert Record.model_validate({"info": raw}).info == expected(name="Alice", age=30, city="NYC")


class Limited(Parser):
    def _parse(self, value: str) -> dict[str, Any]:
        raise ParseLimitError("exhausted")


def test_limit_on_metadata_wrapping_a_union() -> None:
    class Row(BaseModel):
        data: Annotated[dict[str, str] | str, Limited()]

    with pytest.raises(ParseLimitError):
        Row.model_validate({"data": "text"})


class Blocked(BaseModel):
    raw: str


class CatchAll(BaseModel):
    raw: str


class Branches(BaseModel):
    field: Annotated[dict[str, str], Limited()] | str
    model: Annotated[Blocked, Limited()] | Annotated[CatchAll, Format("{raw}")]


@pytest.mark.parametrize("strict", [False, True])
@pytest.mark.parametrize("branch", ["field", "model"])
def test_limit_in_union_branch_aborts_fallback(branch: str, strict: bool) -> None:
    adapter = (
        TypeAdapter(Annotated[dict[str, str], Limited()] | str)
        if branch == "field"
        else TypeAdapter(Annotated[Blocked, Limited()] | Annotated[CatchAll, Format("{raw}")])
    )
    with pytest.raises(ParseLimitError, match="exhausted"):
        adapter.validate_python("text", strict=strict)
    data: dict[str, Any] = {"field": {}, "model": {"raw": "ok"}}
    data[branch] = "text"
    with pytest.raises(ParseLimitError, match="exhausted"):
        Branches.model_validate(data, strict=strict)


def test_user_tags_identify_alternatives_on_the_same_model() -> None:
    from pydantic import Tag

    class Value(BaseModel):
        id: int

    class Batch(BaseModel):
        rows: list[
            Annotated[Value, Format("id={id}"), Tag("record")]
            | Annotated[Value, Json(), Tag("object")]
        ]

    for encoded in (True, False):
        with pytest.raises(ValidationError) as caught:
            if encoded:
                Batch.model_validate_json('{"rows":["id=bad"]}')
            else:
                Batch.model_validate({"rows": ["id=bad"]})
        assert [e["loc"] for e in caught.value.errors()] == [
            ("rows", 0, "record", "id"),
            ("rows", 0, "object"),
        ]
