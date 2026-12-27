# Stringent

Turn text into a validated Pydantic model. The same model can accept a dictionary from another source.

**0.4.0 preview** — The examples require Python 3.11 or later and the new 0.4.0 API. The 0.3.1 release on PyPI lacks `Format` and `Json`. Until 0.4.0 is published, install this revision with Git available.

```bash
python -m pip install "stringent @ git+https://github.com/eddiethedean/stringent.git@a509acb63916b133d07433a12bde20803eeb12ea"
```

```python
from stringent import Format, ParsableModel


class Reading(ParsableModel):
    parser = Format("{station}={value}")
    station: str
    value: float


reading = Reading.parse("oak=3.5")
print(reading.model_dump())
assert reading == Reading.model_validate({"station": "oak", "value": 3.5})
```

**Output:**
```
{'station': 'oak', 'value': 3.5}
```

`Format` splits the text at `=`. Pydantic converts the captured value to a float and validates the fields. [Build your first model](getting-started.md) to see the two steps separately.

## Choose an entry point

| Task | Start here |
| --- | --- |
| Match typed or optional fields | [Format syntax](format-syntax.md) |
| Parse one field or a collection | [Fields and collections](basic-usage.md) |
| Accept several input formats | [Parser chains](chaining.md), [JSON](json-parsing.md) and [regex](regex-parsing.md) |
| Keep usable inputs after a failure | [Error handling](error-handling.md) |
| Write a custom parser | [Advanced patterns](advanced-patterns.md) |
| Use request and response schemas | [FastAPI integration](fastapi-integration.md) |
| Move a project to 0.4.0 | [Migration guide](user-guides/migration-guide.md) |

For method options and exception types, see the [API reference](api-reference.md) and [public signatures](signatures.md).
