"""Adapt extraction to Pydantic's validation and input schema hooks."""

from typing import TYPE_CHECKING, Any, NamedTuple

from pydantic import GetCoreSchemaHandler
from pydantic_core import PydanticCustomError, SchemaValidator, core_schema, to_json

from stringent._targets import rejects_mapping, resolve_target, same_input
from stringent.errors import ParseConfigError, ParseConversionError, ParseMismatch

if TYPE_CHECKING:
    from stringent.parser import Parser


def parser_schema(
    parser: "Parser", source_type: Any, handler: GetCoreSchemaHandler
) -> core_schema.CoreSchema:
    schema = handler(source_type)
    target = resolve_target(schema, handler)
    if rejects_mapping(target, handler):
        raise ParseConfigError(
            f"A parser returns a dictionary. Use a model or mapping instead of {source_type!r}"
        )

    def extract(value: Any) -> Any:
        if not isinstance(value, str):
            return value
        try:
            return parser.parse(value)
        except ParseMismatch as exc:
            raise PydanticCustomError("parse_mismatch", "{message}", {"message": str(exc)}) from exc
        except ParseConversionError as exc:
            raise PydanticCustomError(
                "parse_conversion", "{message}", {"message": str(exc)}
            ) from exc

    inputs = core_schema.union_schema([schema, core_schema.str_schema()])
    parsed = core_schema.no_info_before_validator_function(
        extract, schema, json_schema_input_schema=inputs
    )
    # Keep native union scoring, parent configuration and invocation options
    # whenever Python and JSON accept the same materialized values.
    if same_input(target):
        return parsed

    structured = core_schema.json_schema(schema)
    validator: SchemaValidator | None = None

    def json_input(strict: bool | None) -> core_schema.CoreSchema:
        def validate_input(
            value: Any,
            validate: core_schema.ValidatorFunctionWrapHandler,
            info: core_schema.ValidationInfo,
        ) -> Any:
            nonlocal validator
            if not isinstance(value, str):
                if _json_value(value):
                    return validate(to_json(value))
                return _Native(value)
            if validator is None:
                validator = _compile_python(schema, handler, info.config)
            return validator.validate_python(extract(value), strict=strict, context=info.context)

        return core_schema.with_info_wrap_validator_function(
            validate_input, structured, json_schema_input_schema=inputs
        )

    # ValidationInfo omits the strict override. Two opposite defaults let
    # Pydantic distinguish an omitted override from explicit True and False.
    document = core_schema.lax_or_strict_schema(
        core_schema.lax_or_strict_schema(json_input(False), json_input(None), strict=True),
        json_input(True),
        strict=False,
    )
    # Both structured routes use the caller's handler, retaining alias and
    # extra-field overrides. Only extracted strings need separate validation.
    native = core_schema.no_info_wrap_validator_function(_validate_native, schema)
    return core_schema.json_or_python_schema(
        python_schema=parsed, json_schema=core_schema.chain_schema([document, native])
    )


class _Native(NamedTuple):
    """An outer validator supplied Python data that must bypass JSON encoding."""

    value: Any


def _validate_native(value: Any, validate: core_schema.ValidatorFunctionWrapHandler) -> Any:
    return validate(value.value) if isinstance(value, _Native) else value


def _json_value(value: Any) -> bool:
    """JSON trees cannot contain shared or cyclic containers."""
    pending = [(value, 0)]
    seen: set[int] = set()
    while pending:
        item, depth = pending.pop()
        if item is None or type(item) in (str, int, float, bool):
            continue
        # Deeper containers than Pydantic can decode came from Python too.
        if depth >= 200 or id(item) in seen:
            return False
        seen.add(id(item))
        if type(item) is dict and all(type(k) is str for k in item):
            pending.extend((child, depth + 1) for child in item.values())
        elif type(item) is list:
            pending.extend((child, depth + 1) for child in item)
        else:
            return False
    return True


def _compile_python(
    schema: core_schema.CoreSchema,
    handler: GetCoreSchemaHandler,
    config: core_schema.CoreConfig | None,
) -> SchemaValidator:
    """Compile the inner schema after recursive model definitions are complete.

    Rebuilding from the bare type would discard validators to the left of
    the parser. Only collect references reachable through validation.
    """
    definitions: dict[str, core_schema.CoreSchema] = {}
    pending: list[Any] = [schema]
    while pending:
        node = pending.pop()
        if isinstance(node, (list, tuple)):
            pending.extend(node)
        elif isinstance(node, dict):
            if node.get("type") == "definition-ref":
                ref = node["schema_ref"]
                if ref not in definitions:
                    reference = core_schema.definition_reference_schema(ref)
                    definitions[ref] = handler.resolve_ref_schema(reference)
                    pending.append(definitions[ref])
            elif isinstance(node.get("type"), str):
                pending.extend(
                    v
                    for k, v in node.items()
                    if k
                    not in {
                        "metadata",
                        "serialization",
                        "default",
                        "json_schema_input_schema",
                        "config",
                        "expected",
                    }
                )
            else:
                # Field names can themselves be schema keywords.
                pending.extend(node.values())
    return SchemaValidator(
        core_schema.definitions_schema(schema, list(definitions.values())), config
    )
