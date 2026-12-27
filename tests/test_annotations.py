"""Integration checks using deferred annotations and the public 0.4 API."""

from __future__ import annotations

from typing import Annotated
from unittest.mock import patch

import formatparse
import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from stringent import Format, Json, Parser, Regex


class Item(BaseModel):
    number: int


item_pattern = Json() | Format("item:{number}")
ParsedItem = Annotated[Item, item_pattern]
item_adapter = TypeAdapter(ParsedItem)


class Parent(BaseModel):
    item: ParsedItem | None
    nested: Annotated[Item | None, Format("nested={number}")] = None


class Child(Parent):
    tag: str = "child"


class Required(BaseModel):
    item: Annotated[Item, Format("explicit={number}")]


class Forward(BaseModel):
    item: Annotated[Later, item_pattern]


class Later(Item):
    pass


class Custom(Parser):
    def _parse(self, value: str) -> dict[str, int]:
        return {"number": len(value)}


class CustomRecord(BaseModel):
    item: Annotated[Item | None, Custom()]


def test_typed_config_and_inherited_fields() -> None:
    assert Child.model_validate({"item": "item:5", "nested": "nested=3"}) == Child(
        item=Item(number=5), nested=Item(number=3)
    )
    assert Child.model_validate({"item": None, "nested": None}).item is None
    assert Child.model_validate({"item": '{"number": 2}'}).item == Item(number=2)
    assert item_adapter.validate_python("item:4") == item_adapter.validate_python('{"number":4}')
    assert item_adapter.validate_python(Format("n={number}").parse("n=4")) == Item(number=4)
    assert "parser" not in Item.model_fields


def test_deferred_explicit_required_field() -> None:
    assert Required.model_validate({"item": "explicit=4"}).item.number == 4
    with pytest.raises(ValidationError):
        Required.model_validate({})


def test_forward_reference() -> None:
    Forward.model_rebuild()
    assert Forward.model_validate({"item": "item:9"}).item == Later(number=9)


def test_multiple_inheritance() -> None:
    class Both(Parent, CustomRecord):
        pass

    assert Both.model_validate({"item": "item:8"}).item == Item(number=8)

    class Reverse(CustomRecord, Parent):
        pass

    assert Reverse.model_validate({"item": "xyz"}).item == Item(number=3)


def test_custom_parser_and_no_placeholder_compilation() -> None:
    assert CustomRecord.model_validate({"item": "xyz"}).item == Item(number=3)
    with patch.object(formatparse, "compile", side_effect=AssertionError):
        chain = Json() | Regex(r"n=(?P<number>\d+)") | Custom()
        assert chain.parse("n=7") == {"number": "7"}
        assert chain.parse("xyz") == {"number": 3}
