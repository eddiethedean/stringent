# Error handling

## Failure matrix

Direct calls to `parser.parse(text)` extract a dictionary. When Pydantic calls a parser during validation, it attaches mismatches and conversion failures to the affected input.

| Failure | Direct extraction | Pydantic validation |
| --- | --- | --- |
| Unrecognized text | `ParseMismatch` | `ValidationError` with `parse_mismatch` |
| Malformed JSON, arrays or primitives in `Json()` | `ParseMismatch` | `ValidationError` with `parse_mismatch` |
| Out-of-range JSON number | `ParseConversionError` | `ValidationError` with `parse_conversion` |
| Excessive JSON nesting | `ParseLimitError` | `ParseLimitError` |
| Invalid field | Returns raw fields | `ValidationError` with a field code such as `int_parsing` |
| Failed conversion | `ParseConversionError` | `ValidationError` with `parse_conversion` |
| Resource limit | `ParseLimitError` | `ParseLimitError` |
| Invalid parser configuration | `ParseConfigError` | `ParseConfigError` |

Pydantic reports its own errors, including `json_invalid`, when decoding a document or a `pydantic.Json[T]` field. The table describes Stringent parsers.

Only `ParseMismatch` advances a [parser chain](chaining.md). Invalid patterns usually raise `PatternSyntaxError`, a subclass of `ParseConfigError`, when the parser is constructed.

## Validation errors

Catch `ValidationError` from Pydantic. Each entry in `exc.errors()` has a location tuple (`loc`), a machine-readable code (`type`) and a message (`msg`). An empty location refers to the whole input. Nested locations include field names and collection indices.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format, Json


class Record(BaseModel):
    name: str
    age: int


ParsedRecord = Annotated[Record, Json() | Format("{name} | {age}")]
record_adapter = TypeAdapter(ParsedRecord)

for text in ("unmatched", "Alice | invalid", "Bob | 30"):
    try:
        record = record_adapter.validate_python(text)
    except ValidationError as exc:
        for issue in exc.errors():
            print(issue["loc"], issue["type"])
    else:
        print(record.name, record.age)
```

**Output:**
```
() parse_mismatch
('age',) int_parsing
Bob 30
```

The first string fails extraction. The second yields a dictionary, but Pydantic cannot convert the age to an integer. The third produces a validated model. For batches, keep the original row in the caller if you need to inspect or retry it.

## Conversion failures

A typed capture can match a date that does not exist. Conversion then fails before Pydantic validates the fields, and the next parser never runs.

```python
from datetime import datetime
from typing import Annotated
from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format


class Event(BaseModel):
    date: datetime


ParsedEvent = Annotated[Event, Format("{date:ti}") | Format("{date}")]
event_adapter = TypeAdapter(ParsedEvent)

try:
    event_adapter.validate_python("2024-02-31")
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "parse_conversion"
else:
    raise AssertionError("Expected an invalid calendar date")
```

## Strict mode and limits

With `strict=True`, Pydantic requires an integer for `age`. A plain format capture gives it a string. A JSON number or a typed `{age:d}` capture supplies an integer.

**Continue with `record_adapter` and `ValidationError` from Validation errors.**

```python
assert record_adapter.validate_python('{"name":"Alice","age":30}', strict=True).age == 30
try:
    record_adapter.validate_python("Alice | 30", strict=True)
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "int_type"
else:
    raise AssertionError("Expected strict validation to reject a string age")
```

`ParseLimitError` aborts extraction, including inside a union. Catch it separately if your application can handle excessive JSON nesting or an ambiguous optional layout. Configuration errors also propagate directly. See the [exception reference](api-reference.md#exceptions).
