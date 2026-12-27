from typing import Annotated, Any

import pytest
from pydantic import TypeAdapter, ValidationError

from stringent import Format, Json, ParsableModel, ParseLimitError, Parser
from tests.sample_models import Owner


def test_union_locations_are_stable() -> None:
    data = {"pet": "cat=bad"}
    with pytest.raises(ValidationError) as caught:
        Owner.model_validate(data)
    paths = [e["loc"] for e in caught.value.errors()]
    assert paths == [("pet", "function-wrap[Cat()]", "age"), ("pet", "function-wrap[Dog()]")]
    assert [e.field for e in Owner.try_validate(data).errors] == [
        ".".join(map(str, p)) for p in paths
    ]


class Profile(ParsableModel):
    name: str
    age: int
    city: str


class Pipe(Profile):
    parser = Format("{name} | {age} | {city}")


class Space(Profile):
    parser = Format("{name} {age} {city}")


class Document(Profile):
    parser = Json()


class Record(ParsableModel):
    info: Document | Pipe | Space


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
    class Row(ParsableModel):
        data: Annotated[dict[str, str] | str, Limited()]

    with pytest.raises(ParseLimitError):
        Row.model_validate({"data": "text"})
    assert Row.try_validate({"data": "text"}).errors[0].type == "parse_limit"


class Blocked(ParsableModel):
    parser = Limited()
    raw: str


class CatchAll(ParsableModel):
    parser = Format("{raw}")
    raw: str


class Branches(ParsableModel):
    field: Annotated[dict[str, str], Limited()] | str
    model: Blocked | CatchAll


@pytest.mark.parametrize("strict", [False, True])
@pytest.mark.parametrize("branch", ["field", "model"])
def test_limit_in_union_branch_aborts_fallback(branch: str, strict: bool) -> None:
    adapter = (
        TypeAdapter(Annotated[dict[str, str], Limited()] | str)
        if branch == "field"
        else TypeAdapter(Blocked | CatchAll)
    )
    with pytest.raises(ParseLimitError, match="exhausted"):
        adapter.validate_python("text", strict=strict)
    data: dict[str, Any] = {"field": {}, "model": {"raw": "ok"}}
    data[branch] = "text"
    with pytest.raises(ParseLimitError, match="exhausted"):
        Branches.model_validate(data, strict=strict)
    result = Branches.try_validate(data, strict=strict)
    assert result.partial == {}
    assert [(e.type, e.input) for e in result.errors] == [("parse_limit", data)]
