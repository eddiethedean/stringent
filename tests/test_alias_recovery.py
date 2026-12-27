import json
from collections import defaultdict
from copy import deepcopy
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from stringent import Json, ParsableModel, ParseResult


class Count(BaseModel):
    count: int


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("bad", ["invalid", {}, {"count": "invalid"}, {"Count": 7, "count": "bad"}])
@pytest.mark.parametrize("invalid", ["age", "years", "both"])
def test_union_and_nested_extra_locations(by_alias: bool, bad: Any, invalid: str) -> None:
    class Record(ParsableModel):
        parser = Json()
        model_config = ConfigDict(extra="allow", loc_by_alias=by_alias)
        __pydantic_extra__: dict[str, int | float | Count]
        age: int | float | Count = Field(alias="years")

    data = {"age": 1, "years": 42}
    for key in data:
        if invalid in (key, "both"):
            data[key] = bad
    expected = {key: value for key, value in data.items() if invalid not in (key, "both")}
    for raw in (data, json.dumps(data)):
        result = Record.try_validate(raw)
        assert result.partial == expected
        with pytest.raises(ValidationError) as exc:
            Record.model_validate(raw)
        assert [error.field for error in result.errors] == [
            ".".join(map(str, error["loc"])) for error in exc.value.errors()
        ]


@pytest.mark.parametrize("by_alias", [True, False])
def test_missing_child_in_typed_extra(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(extra="allow", loc_by_alias=by_alias)
        __pydantic_extra__: dict[str, Count]
        age: int = Field(alias="years")

    result = Record.try_validate({"years": 42, "age": {}})
    assert result.partial == {"years": 42}
    assert [(e.field, e.type) for e in result.errors] == [("age.count", "missing")]


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("reverse", [False, True])
def test_wrap_restores_nested_alias_choice(by_alias: bool, reverse: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        age: int = Field(validation_alias=AliasChoices("years", AliasPath("users", 0, "age")))
        key: str

        @model_validator(mode="wrap")
        @classmethod
        def rename(cls, data: Any, handler: Any) -> Any:
            src, dest = (data, "years"), (data["users"][0], "age")
            if reverse:
                src, dest = dest, src
            dest[0][dest[1]] = src[0].pop(src[1])
            try:
                return handler(data)
            finally:
                src[0][src[1]] = dest[0].pop(dest[1])

    data = {"users": [{"age": "bad"}]} if reverse else {"years": "bad", "users": [{}]}
    raw = {"key": "kept", **data}
    before = deepcopy(raw)
    result = Record.try_validate(raw)
    assert raw == before
    assert result.partial == {"key": "kept"}
    assert result.errors[0].field == (
        ("years" if reverse else "users.0.age") if by_alias else "age"
    )


def test_recovery_with_field_name_errors_and_aliased_input() -> None:
    class Entry(ParsableModel):
        model_config = ConfigDict(loc_by_alias=False)
        age: int = Field(alias="years")
        name: str

    result = Entry.try_validate({"name": "Bob", "years": "invalid"})
    assert isinstance(result, ParseResult)
    assert result.partial == {"name": "Bob"}
    assert result.errors[0].field == "age"


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("age", [{}, {"age": "bad"}])
def test_shared_alias_paths_exclude_failed_parent_only(by_alias: bool, age: dict[str, str]) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        name: str = Field(validation_alias=AliasPath("payload", "name"))
        age: int = Field(validation_alias=AliasPath("payload", "age"))
        label: str = Field(alias="age")

    result = Record.try_validate({"payload": {"name": "Ada", **age}, "age": "group"})
    assert result.partial == {"age": "group"}
    assert result.errors[0].field == ("payload.age" if by_alias else "age")
    assert result.errors[0].type == ("int_parsing" if age else "missing")


@pytest.mark.parametrize("by_alias", [True, False])
def test_missing_alias_choice_excludes_incomplete_path(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        name: str = Field(validation_alias=AliasPath("payload", "name"))
        age: int = Field(validation_alias=AliasChoices("years", AliasPath("payload", "age")))
        key: str

    data = {"payload": {"name": "Ada"}, "key": "ok"}
    assert Record.try_validate(data).partial == {"key": "ok"}
    # A supplied higher-priority alias leaves the other input unaffected.
    assert Record.try_validate({**data, "years": "bad"}).partial == data


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("in_place", [True, False])
def test_before_validator_moves_invalid_input_to_alias(by_alias: bool, in_place: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias, populate_by_name=True)
        name: str
        age: int = Field(alias="years")

        @model_validator(mode="before")
        @classmethod
        def normalize(cls, data: dict[str, str]) -> dict[str, str]:
            target = data if in_place else data.copy()
            target["years"] = target.pop("age")
            return target

    result = Record.try_validate({"name": "Ada", "age": "bad"})
    assert result.errors[0].field == ("years" if by_alias else "age")
    assert result.partial == {"name": "Ada"}


class ByAlias(ParsableModel):
    parser = Json()
    key: str
    name: str = Field(validation_alias=AliasPath("payload", "name"))
    age: int = Field(validation_alias=AliasChoices("years", AliasPath("payload", "age")))


class ByName(ByAlias):
    model_config = ConfigDict(loc_by_alias=False)


@given(
    st.fixed_dictionaries(
        {"key": st.just("original")},
        optional={
            "payload": st.fixed_dictionaries(
                {},
                optional={
                    "name": st.one_of(st.just("Ada"), st.none()),
                    "age": st.one_of(st.just("bad"), st.integers(0, 100)),
                },
            ),
            "years": st.one_of(st.just("bad"), st.integers(0, 100)),
        },
    )
)
def test_recovery_equivalence_across_diagnostic_locations(data: dict[str, Any]) -> None:
    aliased = ByAlias.try_validate(data)
    named = ByName.try_validate(data)
    assert aliased.partial == named.partial
    assert [e.type for e in aliased.errors] == [e.type for e in named.errors]
    text = json.dumps(data)
    assert ByAlias.try_validate(text) == aliased
    assert ByName.try_validate(text) == named


def test_recovery_does_not_create_missing_mapping_entries() -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(populate_by_name=True)
        name: str
        age: int = Field(alias="years")

    data: defaultdict[str, str] = defaultdict(str, name="Ada")
    result = Record.try_validate(data)
    assert data == {"name": "Ada"}
    assert result.partial == {"name": "Ada"}
    assert result.errors[0].type == "missing"


def test_alias_path_does_not_index_into_text() -> None:
    class Record(ParsableModel):
        age: int = Field(validation_alias=AliasChoices(AliasPath("values", 0), "age"))
        name: str

    result = Record.try_validate({"values": "42", "age": "bad", "name": "Ada"})
    assert result.partial == {"name": "Ada"}
    assert result.errors[0].field == "age"


def test_recovery_excludes_ignored_keys_and_unselected_aliases() -> None:
    class Row(ParsableModel):
        name: str
        age: int = Field(alias="years")

    result = Row.try_validate({"name": "Ada", "age": "bad", "other": 42})
    assert result.partial == {"name": "Ada"}
    assert result.errors[0].field == "years"


@pytest.mark.parametrize("by_alias", [False, True])
def test_recovery_excludes_alias_choices_and_paths(by_alias: bool) -> None:
    class Person(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        age: int = Field(validation_alias=AliasChoices("years", AliasPath("details", "years")))
        code: int = Field(validation_alias=AliasPath("codes", 0))
        name: str

    for age in ({"years": "bad"}, {"details": {"years": "bad"}}):
        data = {"name": "Bob", "codes": ["bad"], **age}
        result = Person.try_validate(data)
        assert isinstance(result, ParseResult)
        assert result.partial == {"name": "Bob"}
        assert len(result.errors) == 2


@pytest.mark.parametrize("by_alias", [True, False])
def test_wrap_restores_input_after_validation(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(populate_by_name=True, loc_by_alias=by_alias)
        name: str
        age: int = Field(alias="years")

        @model_validator(mode="wrap")
        @classmethod
        def rename(cls, data: Any, handler: Any) -> Any:
            data["years"] = data.pop("age")
            try:
                return handler(data)
            finally:
                data["age"] = data.pop("years")

    data = {"name": "Ada", "age": "bad"}
    assert Record.try_validate(data).partial == {"name": "Ada"}
    assert data == {"name": "Ada", "age": "bad"}


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("invalid", ["age", "years", "both"])
def test_typed_extra_colliding_with_field_name(by_alias: bool, invalid: str) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(extra="allow", loc_by_alias=by_alias)
        __pydantic_extra__: dict[str, int]
        age: int = Field(alias="years")

    data = {"age": 1, "years": 42, "other": 3}
    bad = {key: "bad" for key in ("age", "years") if invalid in (key, "both")}
    result = Record.try_validate({**data, **bad})
    assert result.partial == {k: v for k, v in data.items() if k not in bad}


@pytest.mark.parametrize("by_alias", [True, False])
def test_validator_moves_extra_over_existing_alias(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(populate_by_name=True, loc_by_alias=by_alias, extra="allow")
        age: int = Field(alias="years")

        @model_validator(mode="before")
        @classmethod
        def rename(cls, data: Any) -> Any:
            data["years"] = data.pop("age")
            return data

    result = Record.try_validate({"years": 3, "age": "invalid", "other": 7})
    assert result.partial == {"other": 7}


@pytest.mark.parametrize("by_alias", [True, False])
def test_nested_typed_extra_collision(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(extra="allow", loc_by_alias=by_alias)
        __pydantic_extra__: dict[str, list[int]]
        scores: list[int] = Field(alias="points")

    result = Record.try_validate({"scores": ["bad"], "points": [42]})
    assert result.partial == {"points": [42]}
    assert result.errors[0].field == "scores.0"


def test_recovery_distinguishes_invalid_and_string_keys() -> None:
    class Row(ParsableModel):
        model_config = ConfigDict(extra="allow")
        id: int

    result = Row.try_validate({"id": 1, 7: "invalid", "7": "valid"})
    assert result.partial == {"id": 1, "7": "valid"}
    assert result.errors[0].type == "invalid_key"


def test_extra_input_does_not_discard_valid_alias() -> None:
    class Row(ParsableModel):
        model_config = ConfigDict(extra="forbid", loc_by_alias=False)
        age: int = Field(alias="years")

    result = Row.try_validate({"years": 30, "age": "invalid"})
    assert result.errors[0].type == "extra_forbidden"
    assert result.partial == {"years": 30}


@pytest.mark.parametrize("by_alias", [True, False])
@pytest.mark.parametrize("bad_key", ["unknown", 7])
def test_nested_key_errors_exclude_owning_input(by_alias: bool, bad_key: str | int) -> None:
    class Child(BaseModel):
        model_config = ConfigDict(extra="forbid")
        n: int

    class Parent(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        name: str
        child: Child = Field(alias="payload")

    result = Parent.try_validate({"name": "ok", "payload": {"n": 1, bad_key: 2}})
    assert result.partial == {"name": "ok"}
    assert result.errors[0].field == f"{'payload' if by_alias else 'child'}.{bad_key}"
    assert result.errors[0].type == ("invalid_key" if bad_key == 7 else "extra_forbidden")


@pytest.mark.parametrize("by_alias", [True, False])
def test_nested_extra_with_union_branches(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(extra="allow", loc_by_alias=by_alias)
        __pydantic_extra__: dict[str, dict[str, list[int | float]]]
        scores: int = Field(alias="points")

    data = {"points": 42, "scores": {"home": [1, "bad"]}}
    result = Record.try_validate(data)
    assert result.partial == {"points": 42}
    assert [e.field for e in result.errors] == ["scores.home.1.int", "scores.home.1.float"]


def test_indistinguishable_alias_and_extra_are_both_excluded() -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(extra="allow", loc_by_alias=False)
        __pydantic_extra__: dict[str, str]
        age: int = Field(alias="years")

    shared = "invalid"
    result = Record.try_validate({"years": shared, "age": shared, "name": "Ada"})
    assert result.partial == {"name": "Ada"}


@pytest.mark.parametrize("by_alias", [True, False])
def test_before_validator_removes_original_nested_alias(by_alias: bool) -> None:
    class Record(ParsableModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        age: int = Field(validation_alias=AliasChoices("years", AliasPath("user", "age")))
        name: str = Field(validation_alias=AliasPath("user", "name"))
        key: str

        @model_validator(mode="before")
        @classmethod
        def rename(cls, data: Any) -> Any:
            data["years"] = data["user"].pop("age")
            return data

    result = Record.try_validate({"user": {"name": "Ada", "age": "bad"}, "key": "kept"})
    assert result.partial == {"key": "kept"}
