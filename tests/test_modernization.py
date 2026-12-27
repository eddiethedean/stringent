"""Integration checks using deferred annotations and the public 0.4 API."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Annotated
from unittest.mock import patch

import formatparse
import pytest
from pydantic import ValidationError

from stringent import Format, Json, ParsableModel, ParseLimitError, ParseMismatch, Parser, Regex
from stringent._cache import compile_format


class Item(ParsableModel):
    parser = Json() | Format("item:{number}")
    number: int


class Parent(ParsableModel):
    item: Item | None
    nested: Annotated[Item | None, Format("nested={number}")] = None


class Child(Parent):
    tag: str = "child"


class Required(ParsableModel):
    item: Annotated[Item, Format("explicit={number}")]


class Forward(ParsableModel):
    item: Later


class Later(Item):
    pass


class Custom(Parser):
    def parse(self, value: str) -> dict[str, int]:
        return {"number": len(value)}


class CustomRecord(ParsableModel):
    item: Annotated[Item | None, Custom()]


def test_typed_config_and_inherited_fields() -> None:
    assert Child.model_validate({"item": "item:5", "nested": "nested=3"}) == Child(
        item=Item(number=5), nested=Item(number=3)
    )
    assert Child.model_validate({"item": None, "nested": None}).item is None
    assert Child.model_validate({"item": '{"number": 2}'}).item == Item(number=2)
    assert Item.model_validate("item:4") == Item.model_validate('{"number":4}')
    assert Item.model_validate(Format("n={number}").parse("n=4")) == Item(number=4)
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


def test_concurrent_cache_reuse_and_eviction() -> None:
    compile_format.cache_clear()
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(
            pool.map(lambda i: Item.model_validate(f"item:{i}").number, range(100))
        ) == list(range(100))
    initial = compile_format("item:{number}")
    for i in range(130):
        compile_format(str(i) + "={number}")
    assert compile_format.cache_info().currsize == 128
    assert compile_format("item:{number}") is not initial


def test_invalid_numeric_tail_pruned_before_fallback() -> None:
    pattern = Format("{id}" + "".join(f":{i}={{x{i}?}}" for i in range(20)) + "|{last:d}")
    value = "A" + "".join(f":{i}=a" for i in range(20))
    with (
        patch("stringent.patterns.variations", side_effect=AssertionError),
        pytest.raises(ParseMismatch, match="does not match"),
    ):
        pattern.parse(value + "|Z")
    assert pattern.parse("A|4") == {"id": "A", "last": 4}


def test_ambiguous_search_budget() -> None:
    pattern = "{id}" + "".join(f":{i}={{x{i}?}}" for i in range(14)) + "|{last}"
    value = "A" + "".join(f":{i}=a" for i in range(14)) + "|Z"
    with pytest.raises(ParseLimitError, match="256"):
        (Format(pattern + "!") | Custom()).parse(value)
