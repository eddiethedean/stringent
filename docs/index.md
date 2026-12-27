# Stringent

**String pattern parsing for Pydantic.**

Turn strings into validated Pydantic models using format patterns and regular expressions. Compose parsers, handle optional fields, and preserve Pydantic’s validation errors.

Stringent requires Python 3.11 or later. Pip installs Pydantic 2.14.4 or later and formatparse 0.8.9 or later automatically.

```bash
python -m pip install stringent
```

A greenhouse gateway sends humidity readings as text. Newer sensors send JSON objects. Validate both with the same 0–100 percent range.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter
from stringent import Format


class Reading(BaseModel):
    sensor: str
    humidity: float = Field(ge=0, le=100)


ParsedReading = Annotated[Reading, Format("{sensor}={humidity}%")]
reading_adapter = TypeAdapter(ParsedReading)

reading = reading_adapter.validate_python("north-01=63.5%")
print(reading.model_dump())
assert reading == reading_adapter.validate_python({"sensor": "north-01", "humidity": 63.5})
```

**Output:**
```
{'sensor': 'north-01', 'humidity': 63.5}
```

`Format` splits the text at `=` and consumes the trailing `%`. Pydantic converts the captured humidity to a float and validates the fields. [Build your first model](getting-started.md) to see the two steps separately.

## Why use Stringent with Pydantic?

For a single extraction, `parse`, `formatparse`, or Python’s `re` can give you the named values you need. Pydantic lets you reuse custom input logic with `Annotated` and `BeforeValidator`. That works well when your data needs special handling.

Stringent lets you [combine patterns](chaining.md) with `|`. Only a `ParseMismatch` advances the chain. The input schema includes strings. Pydantic reports the exact field and list index in a [`ValidationError`](error-handling.md) when a reading falls outside the allowed range.

For example, the `ParsedReading` annotation above works inside `list[ParsedReading]` without a separate validator for the list.

**Continue with `ParsedReading` above.**

```python
from pydantic import BaseModel


class Batch(BaseModel):
    readings: list[ParsedReading]


batch = Batch.model_validate(
    {"readings": ["north-01=63.5%", {"sensor": "south-02", "humidity": 52}]}
)
assert [item.humidity for item in batch.readings] == [63.5, 52.0]
```

If you only need to check the shape of a string, use Pydantic’s `Field(pattern=...)`. To extract several fields from that string, use [named regex captures](regex-parsing.md#checking-a-string-or-extracting-fields).

## Choose an entry point

| Task | Start here |
| --- | --- |
| Adapt a working example | [Practical recipes](recipes.md) |
| Match typed or optional fields | [Format syntax](format-syntax.md) |
| Parse one field or a collection | [Fields and collections](basic-usage.md) |
| Accept several input formats | [Parser chains](chaining.md) and [regex](regex-parsing.md) |
| Validate JSON documents, encoded fields or mixed input | [JSON with Pydantic](json-parsing.md) |
| Inspect validation errors | [Error handling](error-handling.md) |
| Write a custom parser | [Advanced patterns](advanced-patterns.md) |
| Use request and response schemas | [FastAPI integration](fastapi-integration.md) |
| Move a project to 0.4.0 | [Migration guide](user-guides/migration-guide.md) |

For method options and exception types, see the [API reference](api-reference.md).
