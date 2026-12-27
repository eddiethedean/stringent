"""Whole-model extraction and typed recovery."""

from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, ClassVar, Self, cast

from pydantic import (
    BaseModel,
    GetCoreSchemaHandler,
    GetJsonSchemaHandler,
    ValidationError,
    model_validator,
)
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema

from stringent.errors import ParseConfigError, ParseLimitError
from stringent.patterns import Parser, input_schema, parse_input, require_parser
from stringent.recovery import ParseError, ParseResult, recover_validation_error


@dataclass(slots=True)
class _Capture:
    model: type[BaseModel]
    data: Any


# Capture only the root input without replacing the caller's validation context.
_pending: ContextVar[_Capture | None] = ContextVar("stringent_pending", default=None)
_active: ContextVar[_Capture | None] = ContextVar("stringent_active", default=None)


class ParsableModel(BaseModel):
    """Set parser on a subclass to accept strings wherever Pydantic validates this model."""

    parser: ClassVar[Parser | None] = None

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        if cls.parser is not None:
            require_parser(cls.parser)

        for name, field in cls.model_fields.items():
            if isinstance(field.default, Parser):
                raise ParseConfigError(
                    f"{cls.__name__}.{name}: put the parser in Annotated instead of a field default"
                )

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        # Scope recovery outside all user validators. A wrap validator may
        # retry its handler, while recursive model validation enters a new scope.
        schema: dict[str, Any] = dict(handler(source))
        ref = schema.pop("ref", None)
        return core_schema.no_info_wrap_validator_function(
            cls._scope, cast(core_schema.CoreSchema, schema), ref=ref
        )

    @classmethod
    def _scope(cls, data: Any, handler: core_schema.ValidatorFunctionWrapHandler) -> Any:
        capture = _pending.get()
        if capture is None and _active.get() is None:
            return handler(data)
        pending = _pending.set(None)
        active = _active.set(capture if capture is not None and capture.model is cls else None)
        try:
            return handler(data)
        finally:
            _active.reset(active)
            _pending.reset(pending)

    @classmethod
    def __get_pydantic_json_schema__(
        cls, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        result = handler(schema)
        if cls.parser is None:
            return result
        # Early Pydantic 2 handlers return a reference to this very model.
        # Wrapping the reference directly would make its definition point to itself.
        return input_schema(handler.resolve_ref_schema(result).copy(), handler)

    @model_validator(mode="before")
    @classmethod
    def _extract(cls, data: Any) -> Any:
        capture = _active.get()
        if capture is not None:
            capture.data = data
        parsed = parse_input(cls.parser, data) if cls.parser is not None else data
        if capture is not None:
            capture.data = parsed.copy() if isinstance(parsed, dict) else parsed
        return parsed

    @classmethod
    def try_validate(
        cls, data: Any, *, strict: bool | None = None, context: Any = None
    ) -> ParseResult[Self]:
        """Run model_validate and collect errors with unaffected raw fields."""
        # Snapshot mappings before user validators can rewrite or mutate them.
        # Text only has fields after extraction, including on a wrap-validator retry.
        structured = isinstance(data, Mapping)
        capture = _Capture(cls, dict(data) if structured else data)
        token = _pending.set(None if structured else capture)
        try:
            value = cls.model_validate(data, strict=strict, context=context)
        except ValidationError as exc:
            return recover_validation_error(cls, capture.data, exc)
        except ParseLimitError as exc:
            return ParseResult(None, {}, (ParseError("", str(exc), "parse_limit", capture.data),))
        finally:
            _pending.reset(token)
        return ParseResult(value, {}, ())
