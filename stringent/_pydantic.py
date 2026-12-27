"""Adapt parser input and failures to Pydantic validation and JSON schemas."""

from typing import TYPE_CHECKING, Any

from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import PydanticCustomError, core_schema

from stringent.errors import ParseConfigError, ParseConversionError, ParseMismatch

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


def _scalar_only(schema: core_schema.CoreSchema) -> bool:
    """Reject known scalar inputs, leaving dictionary-aware validators in control."""
    if (
        schema["type"] == "nullable"
        or schema["type"] == "default"
        or schema["type"] == "function-after"
    ):
        return _scalar_only(schema["schema"])
    if schema["type"] == "union":
        return all(
            _scalar_only(choice[0] if isinstance(choice, tuple) else choice)
            for choice in schema["choices"]
        )
    return schema["type"] in {
        "bool",
        "int",
        "float",
        "decimal",
        "complex",
        "str",
        "bytes",
        "date",
        "time",
        "datetime",
        "timedelta",
        "uuid",
        "url",
        "multi-host-url",
        "none",
    }


def parser_schema(
    parser: "Parser", source_type: Any, handler: GetCoreSchemaHandler
) -> core_schema.CoreSchema:
    schema = handler(source_type)
    if _scalar_only(schema):
        raise ParseConfigError(
            f"A parser returns a dictionary. Use a model or mapping instead of {source_type!r}"
        )
    return core_schema.no_info_before_validator_function(
        lambda value: parse_input(parser, value), schema
    )


def input_schema(schema: JsonSchemaValue, handler: GetJsonSchemaHandler) -> JsonSchemaValue:
    if handler.mode == "serialization" or {"type": "string"} in schema.get("anyOf", []):
        return schema
    return {"anyOf": [schema, {"type": "string"}]}
