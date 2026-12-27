"""Whole-model string extraction for Pydantic."""

from typing import Any, ClassVar, Self

from pydantic import BaseModel, GetCoreSchemaHandler, GetJsonSchemaHandler, model_validator
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema

from stringent._pydantic import input_schema, model_schema, parse_input
from stringent.errors import ParseConfigError
from stringent.parser import Parser
from stringent.recovery import record_input, validate_with_recovery
from stringent.results import ParseResult


class ParsableModel(BaseModel):
    """Set parser on a subclass to accept strings wherever Pydantic validates this model."""

    parser: ClassVar[Parser | None] = None

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        if cls.parser is not None and not isinstance(cls.parser, Parser):
            raise ParseConfigError("Expected a Parser instance")

        for name, field in cls.model_fields.items():
            if isinstance(field.default, Parser):
                raise ParseConfigError(
                    f"{cls.__name__}.{name}: put the parser in Annotated instead of a field default"
                )

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        return model_schema(cls, source, handler)

    @classmethod
    def __get_pydantic_json_schema__(
        cls, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        result = handler(schema)
        return result if cls.parser is None else input_schema(result, handler)

    @model_validator(mode="before")
    @classmethod
    def _extract(cls, data: Any) -> Any:
        try:
            data = parse_input(cls.parser, data)
        finally:
            # A failed retry must replace the previous attempt's captured fields.
            record_input(data)
        return data

    @classmethod
    def try_validate(
        cls, data: Any, *, strict: bool | None = None, context: Any = None
    ) -> ParseResult[Self]:
        """Run model_validate and collect errors with unaffected raw fields."""
        return validate_with_recovery(cls, data, strict=strict, context=context)
