"""Stringent extracts fields once and leaves validation and diagnostics to Pydantic."""

from typing import Annotated, Any, Self

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    WrapValidator,
    model_validator,
)

from stringent import Format, Json


class Row(BaseModel):
    name: str
    age: int


row_adapter = TypeAdapter(Annotated[Row, Json() | Format("{name}:{age}")])


@pytest.mark.parametrize(
    "data", ["Ada:bad", '{"name":"Ada","age":"bad"}', {"name": "Ada", "age": "bad"}]
)
def test_validation_error_across_representations(data: object) -> None:
    with pytest.raises(ValidationError) as caught:
        row_adapter.validate_python(data)
    assert [(e["loc"], e["type"], e["input"]) for e in caught.value.errors()] == [
        (("age",), "int_parsing", "bad")
    ]


def test_before_validator_can_reassign_inputs() -> None:
    class Swapped(Row):
        @model_validator(mode="before")
        @classmethod
        def swap(cls, data: Any) -> Any:
            return {"name": data["age"], "age": data["name"]}

    data = {"name": "bad", "age": "Ada"}
    with pytest.raises(ValidationError) as caught:
        Swapped.model_validate(data)
    error = caught.value.errors()[0]
    assert error["loc"] == ("age",)
    assert error["input"] == "bad"
    assert data == {"name": "bad", "age": "Ada"}
    assert Swapped.model_validate({"name": "42", "age": "Ada"}).age == 42


@pytest.mark.parametrize("by_alias", [True, False])
def test_nested_alias_and_multiple_errors(by_alias: bool) -> None:
    class Person(BaseModel):
        model_config = ConfigDict(loc_by_alias=by_alias)
        age: int = Field(validation_alias=AliasChoices("years", AliasPath("user", "age")))
        count: int

    with pytest.raises(ValidationError) as caught:
        TypeAdapter(list[Annotated[Person, Json()]]).validate_python(
            [{"years": 20, "count": 1}, '{"user":{"age":"bad"},"count":"x"}']
        )
    paths = [e["loc"] for e in caught.value.errors()]
    assert paths == [(1, "user", "age") if by_alias else (1, "age"), (1, "count")]


def test_after_validator_receives_converted_fields() -> None:
    class Interval(BaseModel):
        start: int
        end: int

        @model_validator(mode="after")
        def check_order(self) -> Self:
            if self.start > self.end:
                raise ValueError("Reversed interval")
            return self

    interval_adapter = TypeAdapter(Annotated[Interval, Format("{start}:{end}")])

    with pytest.raises(ValidationError, match="Reversed interval") as caught:
        interval_adapter.validate_python("10:2")
    assert caught.value.errors()[0]["loc"] == ()


class Guarded(BaseModel):
    name: str
    count: int


def check_raw(value: Any) -> Any:
    if isinstance(value, str):
        if value.startswith("#"):
            raise ValueError("Comments forbidden")
        return value.removeprefix("new:")
    return value


GuardedInput = Annotated[Guarded, Json() | Format("{name}:{count}"), BeforeValidator(check_raw)]
guarded = TypeAdapter(GuardedInput)


@given(
    st.one_of(
        st.text(),
        st.integers().map(lambda i: f"new:A:{i}"),
        st.integers().map(lambda i: f"#blocked:{i}"),
        st.integers().map(lambda i: '{"name":"A","count":' + str(i) + "}"),
    ),
    st.booleans(),
)
@example("#blocked:7", False)
@example("new:A:7", False)
@example("A:bad", False)
def test_validation_equivalence(text: str, strict: bool) -> None:
    adapter = TypeAdapter(list[GuardedInput])
    try:
        expected = guarded.validate_python(text, strict=strict)
    except ValidationError as exc:
        with pytest.raises(ValidationError) as caught:
            adapter.validate_python([text], strict=strict)
        assert caught.value.errors(include_context=False) == [
            {**e, "loc": (0, *e["loc"])} for e in exc.errors(include_context=False)
        ]
    else:
        assert adapter.validate_python([text], strict=strict) == [expected]


def test_user_validator_sees_raw_text() -> None:
    assert guarded.validate_python("new:A:7").count == 7
    with pytest.raises(ValidationError, match="Comments forbidden"):
        guarded.validate_python("#blocked:7")


def test_recursive_model_preserves_error_path() -> None:
    class Tree(BaseModel):
        name: str
        child: Annotated["Tree", Json() | Format("{name}")] | None = None

    tree_adapter = TypeAdapter(Annotated[Tree, Json() | Format("{name}")])

    assert tree_adapter.validate_python('{"name":"A","child":"B"}').child == Tree(name="B")
    with pytest.raises(ValidationError) as caught:
        tree_adapter.validate_python('{"name":"A","child":{"name":1}}')
    assert caught.value.errors()[0]["loc"] == ("child", "name")


def test_user_wrap_validator_can_retry() -> None:
    class Retry(BaseModel):
        name: str

    def retry(value: Any, handler: Any) -> Any:
        try:
            return handler(value)
        except ValidationError:
            if isinstance(value, str) and value.startswith("~"):
                return handler(value[1:])
            raise

    adapter = TypeAdapter(Annotated[Retry, Format("name={name}"), WrapValidator(retry)])
    assert adapter.validate_python("~name=Alice").name == "Alice"
    with pytest.raises(ValidationError) as caught:
        adapter.validate_python("~invalid")
    assert caught.value.errors()[0]["type"] == "parse_mismatch"
    assert adapter.validate_python("name=Alice").name == "Alice"
