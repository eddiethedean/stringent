# Stringent

Stringent extends Pydantic with declarative string parsing, so you can define how text becomes structured data alongside your model.

Choose a format pattern, regular expression, or JSON parser. Pydantic validates the extracted fields just as it would for a dictionary.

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

## Why use Stringent with Pydantic?

For a single extraction, `parse`, `formatparse`, or Python’s `re` can give you the named values you need. Pydantic lets you reuse custom input logic with `Annotated` and `BeforeValidator`. That works well when your data needs special handling.

Stringent lets you [combine format, regex, and JSON parsers](chaining.md) with `|`. Only a `ParseMismatch` advances the chain. The generated input schema includes strings, and `ParsableModel.try_validate()` [preserves unaffected raw fields](error-handling.md) when validation fails.

For example, the `Reading` model above works inside `list[Reading]` without a separate validator for the list.

**Continue with the `Reading` model above.**

```python
from pydantic import BaseModel


class Batch(BaseModel):
    readings: list[Reading]


batch = Batch.model_validate({"readings": ["oak=3.5", {"station": "elm", "value": 2}]})
assert [item.value for item in batch.readings] == [3.5, 2.0]
```

If you only need to check the shape of a string, use Pydantic’s `Field(pattern=...)`. To extract several fields from that string, use [named regex captures](regex-parsing.md#checking-a-string-or-extracting-fields).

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
