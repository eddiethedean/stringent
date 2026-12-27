# Getting started

## Installation

**0.4.0 preview** — The examples require Python 3.11 or later and the new 0.4.0 API. The 0.3.1 release on PyPI lacks `Format` and `Json`. Until 0.4.0 is published, install this revision with Git available.

```bash
python -m pip install "stringent @ git+https://github.com/eddiethedean/stringent.git@a509acb63916b133d07433a12bde20803eeb12ea"
```

If you already have a checkout of 0.4.0, run `python -m pip install .` from its root. Both commands install Pydantic and formatparse. After release, use `python -m pip install "stringent==0.4.0"`.

## Give a model its own parser

Define a field for each named placeholder. Use `parse` for text and `model_validate` when callers may pass either a string or a dictionary.

```python
from stringent import Format, ParsableModel


class Sensor(ParsableModel):
    parser = Format("{station}={value}")
    station: str
    value: float


sensor = Sensor.parse("oak=3.5")
print(sensor.station, sensor.value)
assert sensor == Sensor.model_validate({"station": "oak", "value": 3.5})
assert sensor == Sensor.model_validate("oak=3.5")
assert sensor == Sensor.parse("oak:3.5", parser=Format("{station}:{value}"))
```

**Output:**
```
oak 3.5
```

The `parser=` override applies to one call. If the text has no `=`, the default parser raises `ParseMismatch`. If the text matches but the value cannot become a float, Pydantic raises `ValidationError`. See [error handling](error-handling.md) for recovery.

## Extract a dictionary

Call the parser directly to inspect the fields before validation.

```python
from stringent import Format

reading = Format("{station}={value}")
assert reading.parse("oak=3.5") == {"station": "oak", "value": "3.5"}
```

Plain placeholders capture strings. Use [format specifiers](format-syntax.md) for typed captures. To keep an existing Pydantic model and parse only some inputs, continue to [fields and collections](basic-usage.md).
