"""Check which validation options cross the JSON text extraction boundary."""

import json
from datetime import date
from typing import Annotated, Any

import pytest
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    ValidationInfo,
)
from pydantic import Json as Encoded

from stringent import Format, Json


class Basic(BaseModel):
    number: int = Field(alias="n")


class Dated(Basic):
    day: date | None = None


class Restricted(Basic):
    model_config = ConfigDict(extra="forbid", validate_by_name=True, validate_by_alias=False)


class RestrictedDated(Restricted):
    day: date | None = None


pattern = Json() | Format("number={number}") | Format("n={n},{extra}")


def result(validate: Any, value: Any, options: dict[str, Any]) -> object:
    try:
        record = validate(value, **options)
    except ValidationError as exc:
        # Independently extracted dictionaries can enumerate extra keys in either order.
        return sorted((e["loc"], e["type"]) for e in exc.errors())
    return record.number, record.model_extra


@pytest.mark.parametrize("model", [Basic, Dated, Restricted, RestrictedDated])
@pytest.mark.parametrize(
    ("text", "options"),
    [
        ("n=7,x", {"extra": "forbid"}),
        ("n=7,x", {"extra": "allow"}),
        ('{"number":7,"extra":"x"}', {"extra": "ignore"}),
        ('{"number":7,"extra":"x"}', {"extra": "allow"}),
        ("number=7", {"by_name": True}),
        ("number=7", {"by_name": False, "by_alias": True}),
        ('{"n":7}', {"by_name": True, "by_alias": False}),
        ('{"n":7}', {"by_alias": True}),
    ],
)
def test_options_follow_input_origin(model: Any, text: str, options: dict[str, Any]) -> None:
    adapter: TypeAdapter[Any] = TypeAdapter(Annotated[model, pattern])
    data = pattern.parse(text)
    # Python and structured JSON retain the outer call's options.
    assert result(adapter.validate_python, text, options) == result(
        model.model_validate, data, options
    )
    assert result(adapter.validate_json, json.dumps(data), options) == result(
        model.model_validate_json, json.dumps(data), options
    )
    # Only mode-sensitive targets need a separate Python validator.
    inherited = options if model in (Basic, Restricted) else {}
    expected = result(model.model_validate, data, inherited)
    assert result(adapter.validate_json, json.dumps(text), options) == expected
    encoded: TypeAdapter[Any] = TypeAdapter(Encoded[Annotated[model, pattern]])
    assert result(encoded.validate_python, json.dumps(text), options) == expected


@pytest.mark.parametrize("model", [Basic, Dated])
def test_mixed_collection_validation_options(model: Any) -> None:
    class Envelope(BaseModel):
        rows: list[Annotated[model, pattern]]

    data = {"rows": ["n=7,x", {"n": 8, "extra": "x"}]}
    with pytest.raises(ValidationError) as caught:
        Envelope.model_validate_json(json.dumps(data), extra="forbid")
    indices = [0, 1] if model is Basic else [1]
    assert [e["loc"] for e in caught.value.errors()] == [("rows", i, "extra") for i in indices]
    with pytest.raises(ValidationError) as caught:
        Envelope.model_validate(data, extra="forbid")
    assert [e["loc"] for e in caught.value.errors()] == [("rows", 0, "extra"), ("rows", 1, "extra")]


@pytest.mark.parametrize("model", [Basic, Dated])
def test_parent_fields_and_context_across_extraction(model: Any) -> None:
    seen = []
    context = {"request": 7}

    def observe(value: Any, info: ValidationInfo) -> Any:
        assert info.context is context
        seen.append((info.mode, info.field_name, (info.data or {}).get("label")))
        return value

    class Envelope(BaseModel):
        label: str
        row: Annotated[model, BeforeValidator(observe), pattern, AfterValidator(observe)]

    raw = {"label": "parent", "row": '{"n":7}'}
    Envelope.model_validate_json(json.dumps(raw), context=context)
    assert seen == [("python", None, None), ("json", "row", "parent")]
    seen.clear()
    Envelope.model_validate(raw, context=context)
    assert seen == [("python", "row", "parent")] * 2
    seen.clear()
    Envelope.model_validate_json(json.dumps({**raw, "row": {"n": 7}}), context=context)
    assert seen == [("json", "row", "parent")] * 2


@pytest.mark.parametrize("model", [Basic, Dated])
@pytest.mark.parametrize("strict", [True, False])
def test_strict_override_and_error_paths_in_encoded_collections(model: Any, strict: bool) -> None:
    class Batch(BaseModel):
        rows: Encoded[list[Annotated[model, pattern]]]

    data = {"rows": json.dumps([{"n": 1}, '{"n":"2"}'])}
    if strict:
        with pytest.raises(ValidationError) as caught:
            Batch.model_validate(data, strict=True)
        assert [(e["loc"], e["type"]) for e in caught.value.errors()] == [
            (("rows", 1, "n"), "int_type")
        ]
    else:
        assert [row.number for row in Batch.model_validate(data, strict=False).rows] == [1, 2]


@pytest.mark.parametrize("strict", [None, True, False])
def test_mapping_inherits_parent_strictness(strict: bool | None) -> None:
    class Container(BaseModel):
        model_config = ConfigDict(strict=True)
        values: Annotated[dict[str, int], Format("n={n}")]

    data: Any
    for validate, data in (
        (Container.model_validate, {"values": "n=7"}),
        (Container.model_validate_json, '{"values":"n=7"}'),
        (Container.model_validate_json, '{"values":{"n":"7"}}'),
    ):
        if strict is False:
            assert validate(data, strict=strict).values == {"n": 7}
        else:
            with pytest.raises(ValidationError) as caught:
                validate(data, strict=strict)
            assert caught.value.errors()[0]["loc"] == ("values", "n")


def test_mapping_inherits_string_config_with_and_without_date_fields() -> None:
    class Container(BaseModel):
        model_config = ConfigDict(str_to_lower=True, str_max_length=4)
        plain: Annotated[dict[str, str], Format("x={x}")]
        mixed: Annotated[dict[str, str | date], Format("x={x}")]

    item = Container.model_validate_json('{"plain":"x=ABC","mixed":"x=ABC"}')
    assert item.plain == item.mixed == {"x": "abc"}
    with pytest.raises(ValidationError) as caught:
        Container.model_validate_json('{"plain":"x=ABCDE","mixed":"x=ABCDE"}')
    assert {e["loc"][0] for e in caught.value.errors()} == {"plain", "mixed"}


@pytest.mark.parametrize(
    ("raw", "options"),
    [
        ('{"n":7,"unexpected":1}', {"extra": "forbid"}),
        ('{"n":7,"unexpected":1}', {"extra": "allow"}),
        ('{"number":7}', {"by_name": True, "by_alias": False}),
        ('{"n":7}', {"by_name": True, "by_alias": False}),
    ],
)
def test_native_values_preserve_structured_overrides(raw: str, options: dict[str, Any]) -> None:
    day = date(2025, 1, 1)
    enrich = BeforeValidator(lambda data: dict(data, day=day))
    native = TypeAdapter(Annotated[Dated, enrich])
    parsed = TypeAdapter(Annotated[Dated, pattern, enrich])
    assert result(parsed.validate_json, raw, options) == result(native.validate_json, raw, options)
