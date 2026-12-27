# Getting started

Install Stringent on Python 3.11 or later.

```bash
pip install stringent
```

## Extract a dictionary

```python
from stringent import Format

reading = Format("{station}={value}")
assert reading.parse("oak=3.5") == {"station": "oak", "value": "3.5"}
```

Plain placeholders capture strings. A format specifier such as `{count:d}` can extract a number directly. Stringent strips outer whitespace from format inputs and text captures.

## Validate the result

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter


class Reading(BaseModel):
    station: str
    value: float


ParsedReading = Annotated[Reading, reading]
adapter = TypeAdapter(list[ParsedReading])
rows = adapter.validate_python(["oak=3.5", {"station": "pine", "value": 8}])
assert [row.value for row in rows] == [3.5, 8.0]
```

`Annotated` attaches the parser to the input type. After validation you have ordinary `Reading` instances. Use `model_validate` or `TypeAdapter.validate_python` at the input boundary so type checkers can distinguish raw inputs from validated objects.

## Give a model its own parser

```python
from stringent import Json, ParsableModel


class Sensor(ParsableModel):
    parser = Json() | reading
    station: str
    value: float


assert Sensor.parse("oak=3.5") == Sensor.model_validate('{"station":"oak","value":3.5}')
assert Sensor.parse("oak:3.5", parser=Format("{station}:{value}")) == Sensor(
    **reading.parse("oak=3.5")
)
```

The override applies to that call only. Structured inputs continue through Pydantic directly. See [error handling](error-handling.md) for recovery and [basic usage](basic-usage.md) for field patterns.
