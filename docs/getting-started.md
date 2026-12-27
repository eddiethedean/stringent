# Getting started

Use `Annotated` to define a reusable input type that accepts text and dictionaries.

## Installation

Stringent requires Python 3.11 or later. Pip installs Pydantic 2.14.4 or later and formatparse 0.8.9 or later automatically.

```bash
python -m pip install stringent
```

## Choose an interface

| Task | Start with |
| --- | --- |
| Extract a dictionary | `Format(pattern).parse(text)` |
| Validate a standalone record | `TypeAdapter(ParsedReading).validate_python(data)` |
| Parse one field on an existing model | `Annotated[Reading, Format(pattern)]` |
| Validate a list without a wrapper model | `TypeAdapter(list[ParsedReading]).validate_python(rows)` |
| Accept several text formats | `Format(first) \| Format(second)` |
| Decode a JSON-encoded field | Pydantic’s `Json[T]` |
| Accept JSON object strings and text patterns together | Stringent’s `Json() \| Format(pattern)` |
| Inspect invalid fields | Catch `ValidationError` and call `exc.errors()` |
| Validate a complete JSON document | Pydantic’s `model_validate_json` |

The [fields and collections guide](basic-usage.md) defines `Reading` and `ParsedReading`. Attaching a parser to a field leaves the enclosing `BaseModel` API unchanged.

## Validate a record

Define a field for each named placeholder. Build a `TypeAdapter` once and reuse it for both text and dictionaries.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format


class Reading(BaseModel):
    station: str
    value: float


ParsedReading = Annotated[Reading, Format("{station}={value}")]
reading_adapter = TypeAdapter(ParsedReading)

reading = reading_adapter.validate_python("oak=3.5")
print(reading.station, reading.value)
assert reading == reading_adapter.validate_python({"station": "oak", "value": 3.5})
```

**Output:**
```
oak 3.5
```

Pydantic raises `ValidationError` if the text has no `=` or the value cannot become a float. See [error handling](error-handling.md) for the corresponding error codes.

## Extract a dictionary

Call the parser directly to inspect the fields before validation.

```python
from stringent import Format

pattern = Format("{station}={value}")
print(dict(sorted(pattern.parse("oak=3.5").items())))
```

**Output:**
```
{'station': 'oak', 'value': '3.5'}
```

Plain placeholders capture strings. Use [format specifiers](format-syntax.md) for typed captures. To keep an existing Pydantic model and parse only some inputs, continue to [fields and collections](basic-usage.md).
