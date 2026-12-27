# Best practices

- Attach a parser to the smallest type that accepts a string. Reuse the resulting annotation in lists and other containers.
- Use `model_validate_json` for complete documents and `pydantic.Json[T]` for encoded fields. Reserve `stringent.Json()` for [mixed-format strings](../json-parsing.md#mixed-format-records).
- Order parsers from most specific to most permissive. Put `Json()` before a format with a single free-text capture.
- Use distinct separators for nested formats. Choose explicit alternatives when many optional fields create ambiguous layouts.
- Keep custom parser instances stateless. Instances in a class definition may serve many validation calls.
- Use Pydantic validators for domain rules. Pass request-specific information through `context`.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from pydantic import ValidationError, ValidationInfo, field_validator
from stringent import Format


class Reading(BaseModel):
    count: int

    @field_validator("count")
    @classmethod
    def check_limit(cls, value: int, info: ValidationInfo) -> int:
        if info.context and value > info.context["limit"]:
            raise ValueError("Count exceeds the requested limit")
        return value


ParsedReading = Annotated[Reading, Format("{count:d}")]
reading_adapter = TypeAdapter(ParsedReading)

assert reading_adapter.validate_python("4", strict=True, context={"limit": 5}).count == 4
try:
    reading_adapter.validate_python("6", context={"limit": 5})
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("count",)
else:
    raise AssertionError("Expected the request limit to apply")
```

## Next steps

Check the [quick reference](quick-reference.md) or [troubleshoot parsing](troubleshooting.md).
