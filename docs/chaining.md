# Parser chains

Use `|` when several input formats describe the same fields. Put specific parsers first. A generic `Format("{text}")` can consume an entire JSON document as plain text.

```python
from stringent import Chain, Format, Json

pair = Format("{name} | {age}")
csv = Format("{name}, {age}")
parser = Json() | pair | csv
assert parser == Chain([Json(), pair, csv])
assert parser.parse('{"name":"Ada","age":31}')["age"] == 31
assert parser.parse("Ada | 31")["age"] == "31"
assert parser.parse("Ada, 31")["name"] == "Ada"
```

## When fallback stops

Only `ParseMismatch` advances the chain. Once extraction succeeds, Pydantic validates the resulting dictionary once. A validation failure ends that attempt, even if a later parser could interpret the text differently.

```python
from stringent import Format, ParsableModel


class Event(ParsableModel):
    parser = Format("{id}") | Format("event={id:d}")
    id: int


result = Event.try_parse("event=7")
assert result.errors[0].field == "id"
assert Event.parse("event=7", parser=Format("event={id:d}")).id == 7
```

In this example, moving `Format("event={id:d}")` first would let both `"event=7"` and `"7"` validate. Conversion failures and resource limits also stop the chain. See [error handling](error-handling.md) for diagnostics and [union types](advanced-patterns.md#union-types) for a different way to select between models.
