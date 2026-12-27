# Stringent

Turn text into a validated Pydantic model. The same model can accept a dictionary from another source.

Stringent requires Python 3.11 or later. Pip installs Pydantic 2.5 or later and formatparse 0.8.9 or later automatically.

```bash
python -m pip install stringent
```

```python
from stringent import Format, ParsableModel


class Reading(ParsableModel):
    parser = Format("{station}={value}")
    station: str
    value: float


reading = Reading.model_validate("oak=3.5")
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
