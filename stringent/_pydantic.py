"""Adapt parser input and failures to Pydantic validation and JSON schemas."""

from typing import TYPE_CHECKING, Any

from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import PydanticCustomError, core_schema, to_json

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


def _rejects_mapping(
    schema: core_schema.CoreSchema,
    handler: GetCoreSchemaHandler,
    seen: frozenset[str] = frozenset(),
) -> bool:
    """Reject known scalar inputs, leaving dictionary-aware validators in control."""
    if schema["type"] == "definition-ref":
        ref = schema["schema_ref"]
        if ref in seen:
            return False
        try:
            target = handler.resolve_ref_schema(schema)
        except LookupError:
            return False  # A recursive model may still be under construction.
        return _rejects_mapping(target, handler, seen | {ref})
    if (
        schema["type"] == "nullable"
        or schema["type"] == "default"
        or schema["type"] == "function-after"
    ):
        return _rejects_mapping(schema["schema"], handler, seen)
    if schema["type"] == "union":
        return all(
            _rejects_mapping(choice[0] if isinstance(choice, tuple) else choice, handler, seen)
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
        "literal",
        "list",
        "set",
        "frozenset",
        "tuple",
        "tuple-positional",
        "tuple-variable",
    }


def parser_schema(
    parser: "Parser", source_type: Any, handler: GetCoreSchemaHandler
) -> core_schema.CoreSchema:
    schema = handler(source_type)
    if _rejects_mapping(schema, handler):
        raise ParseConfigError(
            f"A parser returns a dictionary. Use a model or mapping instead of {source_type!r}"
        )
    return core_schema.no_info_before_validator_function(
        lambda value: parse_input(parser, value), preserve_json(schema)
    )


def preserve_json(schema: core_schema.CoreSchema) -> core_schema.CoreSchema:
    """Restore JSON validation after a Python before-validator materializes input."""
    # Unconstrained values can contain arbitrary Python objects supplied by a parser.
    # They require no JSON-specific coercion and must retain their original types.
    if schema["type"] in {"any", "is-instance", "bool", "int", "float", "str", "none"}:
        return schema
    if schema["type"] == "dict":
        values = schema.get("values_schema")
        keys = schema.get("keys_schema")
        if (not keys or keys["type"] in {"str", "any"}) and (not values or values["type"] == "any"):
            return schema
    return core_schema.json_or_python_schema(
        json_schema=core_schema.no_info_before_validator_function(
            to_json, core_schema.json_schema(schema)
        ),
        python_schema=schema,
        metadata={"pydantic_js_annotation_functions": [lambda _schema, handler: handler(schema)]},
    )


def input_schema(schema: JsonSchemaValue, handler: GetJsonSchemaHandler) -> JsonSchemaValue:
    if handler.mode == "serialization" or {"type": "string"} in schema.get("anyOf", []):
        return schema
    return {"anyOf": [schema, {"type": "string"}]}
