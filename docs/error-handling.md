# Error handling

## Failure matrix

Direct calls to `parser.parse(text)` extract a dictionary. When Pydantic calls a parser during validation, it attaches mismatches and conversion failures to the affected input.

| Failure | Direct extraction | Pydantic validation |
| --- | --- | --- |
| Unrecognized text | `ParseMismatch` | `ValidationError` with `parse_mismatch` |
| Invalid field | Returns raw fields | `ValidationError` with a field code such as `int_parsing` |
| Failed conversion | `ParseConversionError` | `ValidationError` with `parse_conversion` |
| Resource limit | `ParseLimitError` | `ParseLimitError` |
| Invalid parser configuration | `ParseConfigError` | `ParseConfigError` |

Only `ParseMismatch` advances a [parser chain](chaining.md). Invalid patterns usually raise `PatternSyntaxError`, a subclass of `ParseConfigError`, when the parser is constructed.

## Validation errors

Catch `ValidationError` from Pydantic. Each entry in `exc.errors()` has a location tuple (`loc`), a machine-readable code (`type`) and a message (`msg`). An empty location refers to the whole input. Nested locations include field names and collection indices.

```python
from pydantic import ValidationError
from stringent import Format, Json, ParsableModel


class Record(ParsableModel):
    parser = Json() | Format("{name} | {age}")
    name: str
    age: int


for text in ("unmatched", "Alice | invalid", "Bob | 30"):
    try:
        record = Record.model_validate(text)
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
from pydantic import ValidationError
from stringent import Format, ParsableModel


class Event(ParsableModel):
    parser = Format("{date:ti}") | Format("{date}")
    date: datetime


try:
    Event.model_validate("2024-02-31")
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "parse_conversion"
else:
    raise AssertionError("Expected an invalid calendar date")
```

## Strict mode and limits

With `strict=True`, Pydantic requires an integer for `age`. A plain format capture gives it a string. A JSON number or a typed `{age:d}` capture supplies an integer.

**Continue with `Record` and `ValidationError` from Validation errors.**

```python
assert Record.model_validate('{"name":"Alice","age":30}', strict=True).age == 30
try:
    Record.model_validate("Alice | 30", strict=True)
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "int_type"
else:
    raise AssertionError("Expected strict validation to reject a string age")
```

`ParseLimitError` aborts extraction, including inside a union. Catch it separately if your application can handle excessive JSON nesting or an ambiguous optional layout. Configuration errors also propagate directly. See the [exception reference](api-reference.md#exceptions).
