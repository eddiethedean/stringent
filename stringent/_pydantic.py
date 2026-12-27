"""Adapt parser input and failures to Pydantic validation and JSON schemas."""

from typing import TYPE_CHECKING, Any, cast

from pydantic import BaseModel, GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import PydanticCustomError, core_schema

from stringent.errors import ParseConversionError, ParseMismatch
from stringent.recovery import recovery_scope

if TYPE_CHECKING:
    from stringent.parser import Parser


def parse_input(parser: "Parser | None", value: Any) -> Any:
    """Translate extraction failures into field-local validation errors."""
    if parser is None or not isinstance(value, str):
        return value
    try:
        return parser.parse(value)
    except ParseMismatch as exc:
        raise PydanticCustomError("parse_mismatch", "{message}", {"message": str(exc)}) from exc
    except ParseConversionError as exc:
        raise PydanticCustomError("parse_conversion", "{message}", {"message": str(exc)}) from exc


def parser_schema(
    parser: "Parser", source_type: Any, handler: GetCoreSchemaHandler
) -> core_schema.CoreSchema:
    return core_schema.no_info_before_validator_function(
        lambda value: parse_input(parser, value), handler(source_type)
    )


def input_schema(schema: JsonSchemaValue, handler: GetJsonSchemaHandler) -> JsonSchemaValue:
    if handler.mode == "serialization" or {"type": "string"} in schema.get("anyOf", []):
        return schema
    return {"anyOf": [schema, {"type": "string"}]}


def model_schema(
    model: type[BaseModel], source: Any, handler: GetCoreSchemaHandler
) -> core_schema.CoreSchema:
    """Scope recovery outside all user validators, including wrap-validator retries."""

    def scoped(data: Any, validate: core_schema.ValidatorFunctionWrapHandler) -> Any:
        return recovery_scope(model, data, validate)

    # Pydantic uses the callable name as the branch label in union errors.
    scoped.__name__ = model.__name__
    schema: dict[str, Any] = dict(handler(source))
    ref = schema.pop("ref", None)
    return core_schema.no_info_wrap_validator_function(
        scoped, cast(core_schema.CoreSchema, schema), ref=ref
    )
