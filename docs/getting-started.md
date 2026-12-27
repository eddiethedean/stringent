# Getting started

Use `Annotated` to define a reusable input type that accepts text and dictionaries.

## Installation

Stringent requires Python 3.11 or later. Pip installs Pydantic 2.14.4 or later and formatparse 0.8.9 or later automatically.

```bash
python -m pip install stringent
```

## Validate a record

A greenhouse sensor reports relative humidity as `north-01=63.5%`. Match the percent sign literally and require a reading between 0 and 100. Build a `TypeAdapter` once and reuse it for both text and dictionaries.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter
from stringent import Format


class Reading(BaseModel):
    sensor: str
    humidity: float = Field(ge=0, le=100)


pattern = Format("{sensor}={humidity}%")
ParsedReading = Annotated[Reading, pattern]
reading_adapter = TypeAdapter(ParsedReading)

reading = reading_adapter.validate_python("north-01=63.5%")
print(reading.sensor, reading.humidity)
assert reading == reading_adapter.validate_python({"sensor": "north-01", "humidity": 63.5})
```

**Output:**
```
north-01 63.5
```

Pydantic raises `ValidationError` if the text has no `=` or the humidity is missing, nonnumeric or outside the allowed range. See [error handling](error-handling.md) for the corresponding error codes.

## Reuse the same type

| Task | Example |
| --- | --- |
| Define the type | `ParsedReading = Annotated[Reading, pattern]` |
| Validate one record | `TypeAdapter(ParsedReading)` |
| Validate a list | `TypeAdapter(list[ParsedReading])` |
| Declare a model field | `reading: ParsedReading` |
| Inspect captures | `pattern.parse(text)` |

Use [parser chains](chaining.md) to combine patterns. For a complete JSON document use `model_validate_json` or `TypeAdapter.validate_json`. See [JSON with Pydantic](json-parsing.md) to choose a decoder.

## Extract a dictionary

Call the parser directly to inspect the fields before validation.

```python
from stringent import Format

pattern = Format("{sensor}={humidity}%")
print(dict(sorted(pattern.parse("north-01=63.5%").items())))
```

**Output:**
```
{'humidity': '63.5', 'sensor': 'north-01'}
```

Plain placeholders capture strings. Use [format specifiers](format-syntax.md) for typed captures. To keep an existing Pydantic model and parse only some inputs, continue to [fields and collections](basic-usage.md).
