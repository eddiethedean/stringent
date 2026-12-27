# Parser chains

Use `|` when several input formats describe the same fields. Put specific parsers first.

```python
from stringent import Format

pair = Format("{name} | {age}")
comma_delimited = Format("{name}, {age}")
parser = pair | comma_delimited
assert parser.parse("Ada | 31")["age"] == "31"
print(dict(sorted(parser.parse("Ada, 31").items())))
```

**Output:**
```
{'age': '31', 'name': 'Ada'}
```

If the same field also accepts encoded JSON objects, prepend `Json()` to the chain. This lets JSON numbers retain their types before a general pattern can capture them as text. See [mixed-format records](json-parsing.md#mixed-format-records).

## When fallback stops

Only `ParseMismatch` advances the chain. Once extraction succeeds, Pydantic validates the resulting dictionary once. A validation failure ends that attempt, even if a later parser could interpret the text differently.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format


class Event(BaseModel):
    id: int


ParsedEvent = Annotated[Event, Format("{id}") | Format("event={id:d}")]
event_adapter = TypeAdapter(ParsedEvent)

try:
    event_adapter.validate_python("event=7")
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("id",)
else:
    raise AssertionError("Expected the first parser to capture the entire string")


ordered = TypeAdapter(Annotated[Event, Format("event={id:d}") | Format("{id}")])

assert ordered.validate_python("event=7") == ordered.validate_python("7")
```

Putting `Format("event={id:d}")` first lets both `"event=7"` and `"7"` validate. Conversion failures and resource limits also stop the chain. See [error handling](error-handling.md) for diagnostics and [union types](advanced-patterns.md#union-types) for a different way to select between models.

## Next steps

Try [JSON objects](json-parsing.md) or [regex captures](regex-parsing.md).
