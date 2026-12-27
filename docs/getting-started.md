# Getting started

Declare a string format on a Pydantic model, then validate text and dictionaries with the same `model_validate()` call.

## Installation

Stringent requires Python 3.11 or later. Pip installs Pydantic 2.5 or later and formatparse 0.8.9 or later automatically.

```bash
python -m pip install stringent
```

## Choose an interface

| Task | Start with |
| --- | --- |
| Extract a dictionary | `Format(pattern).parse(text)` |
| Accept text wherever a model is validated | `ParsableModel` with a class-level `parser` |
| Parse one field on an existing model | `Annotated[Reading, Format(pattern)]` |
| Validate a list without a wrapper model | `TypeAdapter(list[ParsedReading]).validate_python(rows)` |
| Accept several formats | `Json() \| Format(pattern)` |
| Collect errors and partial input | `Sensor.try_validate(data)` |
| Validate a complete JSON document | Pydantic’s `model_validate_json` |

The [fields and collections guide](basic-usage.md) defines `Reading` and `ParsedReading`. Only `ParsableModel` adds recovery methods. Attaching a parser to a field leaves the enclosing `BaseModel` API unchanged.

## Give a model its own parser

Define a field for each named placeholder. Call `model_validate` for both text and dictionaries.

```python
from stringent import Format, ParsableModel


class Sensor(ParsableModel):
    parser = Format("{station}={value}")
    station: str
    value: float


sensor = Sensor.model_validate("oak=3.5")
print(sensor.station, sensor.value)
assert sensor == Sensor.model_validate({"station": "oak", "value": 3.5})
```

**Output:**
```
oak 3.5
```

Pydantic raises `ValidationError` if the text has no `=` or the value cannot become a float. See [error handling](error-handling.md) for recovery.

## Extract a dictionary

Call the parser directly to inspect the fields before validation.

```python
from stringent import Format

reading = Format("{station}={value}")
print(dict(sorted(reading.parse("oak=3.5").items())))
```

**Output:**
```
{'station': 'oak', 'value': '3.5'}
```

Plain placeholders capture strings. Use [format specifiers](format-syntax.md) for typed captures. To keep an existing Pydantic model and parse only some inputs, continue to [fields and collections](basic-usage.md).
