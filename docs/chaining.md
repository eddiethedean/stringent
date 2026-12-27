# Parser chains

Use `|` when several input formats describe the same fields. Put specific parsers first. A generic `Format("{text}")` can consume an entire JSON document as plain text.

```python
from stringent import Format, Json

pair = Format("{name} | {age}")
comma_delimited = Format("{name}, {age}")
parser = Json() | pair | comma_delimited
assert parser.parse('{"name":"Ada","age":31}')["age"] == 31
assert parser.parse("Ada | 31")["age"] == "31"
print(dict(sorted(parser.parse("Ada, 31").items())))
```

**Output:**
```
{'age': '31', 'name': 'Ada'}
```

## When fallback stops

Only `ParseMismatch` advances the chain. Once extraction succeeds, Pydantic validates the resulting dictionary once. A validation failure ends that attempt, even if a later parser could interpret the text differently.

```python
from pydantic import ValidationError
from stringent import Format, ParsableModel


class Event(ParsableModel):
    parser = Format("{id}") | Format("event={id:d}")
    id: int


try:
    Event.model_validate("event=7")
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("id",)
else:
    raise AssertionError("Expected the first parser to capture the entire string")


class OrderedEvent(ParsableModel):
    parser = Format("event={id:d}") | Format("{id}")
    id: int


assert OrderedEvent.model_validate("event=7") == OrderedEvent.model_validate("7")
```

Putting `Format("event={id:d}")` first lets both `"event=7"` and `"7"` validate. Conversion failures and resource limits also stop the chain. See [error handling](error-handling.md) for diagnostics and [union types](advanced-patterns.md#union-types) for a different way to select between models.

## Next steps

Try [JSON objects](json-parsing.md) or [regex captures](regex-parsing.md).
