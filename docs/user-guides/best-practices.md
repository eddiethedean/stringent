# Best practices

- Attach a parser to the smallest type that accepts a string. Reuse the resulting annotation in lists and other containers.
- Order parsers from most specific to most permissive. Put `Json()` before a format with a single free-text capture.
- Use distinct separators for nested formats. Choose explicit alternatives when many optional fields create ambiguous layouts.
- Keep custom parser instances stateless. Instances in a class definition may serve many validation calls.
- Use Pydantic validators for domain rules. Pass request-specific information through `context`.

```python
from pydantic import ValidationError, ValidationInfo, field_validator
from stringent import Format, ParsableModel


class Reading(ParsableModel):
    parser = Format("{count:d}")
    count: int

    @field_validator("count")
    @classmethod
    def check_limit(cls, value: int, info: ValidationInfo) -> int:
        if info.context and value > info.context["limit"]:
            raise ValueError("Count exceeds the requested limit")
        return value


assert Reading.model_validate("4", strict=True, context={"limit": 5}).count == 4
try:
    Reading.model_validate("6", context={"limit": 5})
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("count",)
else:
    raise AssertionError("Expected the request limit to apply")
```

## Next steps

Check the [quick reference](quick-reference.md) or [troubleshoot parsing](troubleshooting.md).
