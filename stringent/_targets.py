"""Inspect compiled inputs once, while Pydantic builds the schema.

Annotation introspection alone cannot tell whether a validator accepts a
dictionary, especially through an alias or a custom schema.
"""

from typing import Any, get_origin

from pydantic import AnyUrl, GetCoreSchemaHandler, IPvAnyAddress, IPvAnyInterface, IPvAnyNetwork
from pydantic_core import core_schema


def resolve_target(
    schema: core_schema.CoreSchema, handler: GetCoreSchemaHandler
) -> core_schema.CoreSchema:
    """Inspect a reference without replacing it in Pydantic's schema."""
    if schema["type"] == "definition-ref":
        try:
            return handler.resolve_ref_schema(schema)
        except LookupError:
            pass  # A recursive model may still be under construction.
    return schema


def rejects_mapping(
    schema: core_schema.CoreSchema,
    handler: GetCoreSchemaHandler,
    seen: frozenset[str] = frozenset(),
) -> bool:
    """Reject known scalar inputs, leaving dictionary-aware validators in control."""
    if schema["type"] == "definition-ref":
        ref = schema["schema_ref"]
        if ref in seen:
            return False
        return rejects_mapping(resolve_target(schema, handler), handler, seen | {ref})
    if (
        schema["type"] == "nullable"
        or schema["type"] == "default"
        or schema["type"] == "function-after"
    ):
        return rejects_mapping(schema["schema"], handler, seen)
    if schema["type"] == "model" and schema.get("root_model"):
        return rejects_mapping(schema["schema"], handler, seen)
    if schema["type"] == "json-or-python":
        return rejects_mapping(schema["python_schema"], handler, seen)
    if schema["type"] == "chain":
        return rejects_mapping(schema["steps"][0], handler, seen)
    if schema["type"] == "is-instance":
        cls: Any = schema["cls"]
        cls = get_origin(cls) or cls
        try:
            return not issubclass(dict, cls)
        except TypeError:
            return False
    if schema["type"] == "function-wrap":
        serializer = schema.get("serialization") or {}
        owner = getattr(serializer.get("function"), "__self__", None)
        return isinstance(owner, type) and issubclass(owner, AnyUrl)
    if schema["type"] == "function-plain":
        return getattr(schema["function"]["function"], "__self__", None) in (
            IPvAnyAddress,
            IPvAnyInterface,
            IPvAnyNetwork,
        )
    if schema["type"] == "lax-or-strict":
        return rejects_mapping(schema["lax_schema"], handler, seen) and rejects_mapping(
            schema["strict_schema"], handler, seen
        )
    if schema["type"] == "union":
        return all(
            rejects_mapping(choice[0] if isinstance(choice, tuple) else choice, handler, seen)
            for choice in schema["choices"]
        )
    return schema["type"] in {
        "enum",
        "is-subclass",
        "callable",
        "fraction",
        "named-tuple",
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
        "json",
        "deque",
        "list",
        "set",
        "frozenset",
        "tuple",
    }


def same_input(schema: core_schema.CoreSchema) -> bool:
    """Can this schema validate materialized JSON with its Python rules?

    Inspect only schema nodes, never user data. Stop at references and custom
    validators. Types such as dates and tuples need Pydantic's JSON rules.
    """
    if schema["type"] == "model":
        return same_input(schema["schema"])
    if schema["type"] == "model-fields":
        return not schema.get("extras_schema") and all(
            same_input(field["schema"]) for field in schema["fields"].values()
        )
    if schema["type"] == "list":
        items = schema.get("items_schema")
        return not items or same_input(items)
    if schema["type"] == "dict":
        keys, values = schema.get("keys_schema"), schema.get("values_schema")
        return (not keys or keys["type"] in {"str", "any"}) and (not values or same_input(values))
    return schema["type"] in {"any", "is-instance", "bool", "int", "float", "str", "none"}
