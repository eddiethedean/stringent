"""Whole-model extraction and typed recovery."""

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

from stringent.errors import ParseConfigError, ParseConversionError, ParseLimitError, ParseMismatch
from stringent.patterns import Parser, Pattern, input_schema, is_parser, parse_input
from stringent.recovery import ParseError, ParseResult, recover_validation_error


@dataclass(slots=True)
class _Call:
    model: type[BaseModel]
    parser: Parser | None
    data: Any


# Pass per-call options without replacing the caller's Pydantic validation context.
_pending: ContextVar[_Call | None] = ContextVar("stringent_pending", default=None)
_active: ContextVar[_Call | None] = ContextVar("stringent_active", default=None)


class ParsableModel(BaseModel):
    """Set parser on a subclass to accept strings wherever Pydantic validates this model."""

    parser: ClassVar[Parser | None] = None

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        if cls.parser is not None and not is_parser(cls.parser):
            raise ParseConfigError(f"{cls.__name__}.parser must implement Parser")

        for name, field in cls.model_fields.items():
            if isinstance(field.default, Pattern):
                raise ParseConfigError(
                    f"{cls.__name__}.{name}: put the parser in Annotated instead of a field default"
                )

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        # Scope the override outside all user validators. A wrap validator may
        # retry its handler, while recursive model validation enters a new scope.
        schema: dict[str, Any] = dict(handler(source))
        ref = schema.pop("ref", None)
        return core_schema.no_info_wrap_validator_function(
            cls._scope, cast(core_schema.CoreSchema, schema), ref=ref
        )

    @classmethod
    def _scope(cls, data: Any, handler: core_schema.ValidatorFunctionWrapHandler) -> Any:
        call = _pending.get()
        if call is None and _active.get() is None:
            return handler(data)
        pending = _pending.set(None)
        active = _active.set(call if call is not None and call.model is cls else None)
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
        call = _active.get()
        if call is None or call.model is not cls:
            return parse_input(cls.parser, data) if cls.parser is not None else data
        call.data = data
        parsed = parse_input(call.parser, data) if call.parser is not None else data
        call.data = parsed.copy() if isinstance(parsed, dict) else parsed
        return parsed

    @classmethod
    def _validate_call(cls, call: _Call, strict: bool | None, context: Any) -> Self:
        token = _pending.set(call)
        try:
            return cls.model_validate(call.data, strict=strict, context=context)
        finally:
            _pending.reset(token)

    @classmethod
    def _parser(cls, value: str, parser: Parser | None) -> Parser:
        if not isinstance(value, str):
            raise TypeError(f"Expected string, got {type(value).__name__}")
        chosen = cls.parser if parser is None else parser
        if chosen is None:
            raise ParseConfigError(f"Set {cls.__name__}.parser or pass parser= explicitly")
        if parser is not None and not is_parser(parser):
            raise ParseConfigError("parser must implement Parser")
        return chosen

    @classmethod
    def parse(
        cls,
        value: str,
        *,
        parser: Parser | None = None,
        strict: bool | None = None,
        context: Any = None,
    ) -> Self:
        """Extract and validate a string. A per-call parser overrides the model parser."""
        call = _Call(cls, cls._parser(value, parser), value)
        try:
            return cls._validate_call(call, strict, context)
        except ValidationError as exc:
            # Preserve standalone extraction errors only at the root.
            errors = exc.errors()
            if len(errors) == 1 and not errors[0]["loc"]:
                error = errors[0]
                if error["type"] == "parse_mismatch":
                    raise ParseMismatch(error["msg"]) from exc
                if error["type"] == "parse_conversion":
                    raise ParseConversionError(error["msg"]) from exc
            raise

    @classmethod
    def try_parse(
        cls,
        value: str,
        *,
        parser: Parser | None = None,
        strict: bool | None = None,
        context: Any = None,
    ) -> ParseResult[Self]:
        """Parse a string and return a typed result, retaining unaffected input on failure."""
        return cls._validate_result(_Call(cls, cls._parser(value, parser), value), strict, context)

    @classmethod
    def try_validate(
        cls, data: Any, *, strict: bool | None = None, context: Any = None
    ) -> ParseResult[Self]:
        """Validate strings or structured input, collecting errors instead of raising them."""
        return cls._validate_result(_Call(cls, cls.parser, data), strict, context)

    @classmethod
    def _validate_result(cls, call: _Call, strict: bool | None, context: Any) -> ParseResult[Self]:
        try:
            value = cls._validate_call(call, strict, context)
        except ValidationError as exc:
            return recover_validation_error(cls, call.data, exc)
        except ParseLimitError as exc:
            return ParseResult(None, {}, (ParseError("", str(exc), "parse_limit", call.data),))
        return ParseResult(value, {}, ())
