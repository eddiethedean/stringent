"""Whole-model string extraction for Pydantic."""

from typing import Any, ClassVar

from pydantic import BaseModel, GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema

from stringent._pydantic import input_schema, parse_input, preserve_json
from stringent.errors import ParseConfigError
from stringent.parser import Parser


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
    def __get_pydantic_json_schema__(
        cls, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        result = handler(schema)
        return result if cls.parser is None else input_schema(result, handler)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        schema = handler(source)
        if cls.parser is not None:
            # Keep user model validators outside extraction, including before validators
            # that inspect the raw input. Preserve the model itself and its reference.
            node: Any = schema
            while node["type"] in ("function-before", "function-after", "function-wrap", "model"):
                if node["schema"]["type"] == "model-fields":
                    fields = node["schema"]
                    for field in fields["fields"].values():
                        # Defaults and assignment belong to the native model-fields validator.
                        target = field
                        if target["schema"]["type"] == "default":
                            target = target["schema"]
                        target["schema"] = preserve_json(target["schema"])
                    node["schema"] = core_schema.no_info_before_validator_function(
                        lambda value: parse_input(cls.parser, value), fields
                    )
                    break
                node = node["schema"]
        return schema
