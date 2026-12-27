# Error handling

## Raising methods

Use `parse` for a string and `model_validate` for mixed input. Both raising and recovery methods pass the original input through the same model validators.

```python
from stringent import Format, Json, ParsableModel


class Record(ParsableModel):
    parser = Json() | Format("{name} | {age}")
    name: str
    age: int


assert Record.parse("Alice | 30").age == 30
```

**Continue with `Record` from Raising methods to see a mismatch.**

```python
# example: raises ParseMismatch
Record.parse("unknown")
```

**Continue with `Record` to see a field validation failure.**

```python
# example: raises ValidationError
Record.parse("Alice | invalid")
```

Inside Pydantic validation a mismatch becomes a `ValidationError` entry with type `parse_mismatch` at the relevant field. `Record.parse` raises `ParseMismatch` directly for a top-level extraction failure.

## Typed recovery

`try_parse` and `try_validate` return `ParseResult[Record]` on both success and failure. Check `ok` explicitly.

**Continue with `Record` from Raising methods.**

```python
result = Record.try_parse("Alice | invalid")
if result.ok:
    print(result.unwrap().name)
else:
    print(result.partial)
    for issue in result.errors:
        print(issue.field, issue.type)
```

**Output:**
```
{'name': 'Alice'}
age int_parsing
```

**Continue with `result` from the preceding example.**

```python
assert Record.try_validate('{"name":"Alice","age":"invalid"}') == result
assert Record.try_validate({"name": "Alice", "age": "invalid"}) == result
assert Record.try_validate({"name": "Alice", "age": 30}).unwrap().age == 30
```

- `value` holds the validated model on success and `None` on failure.
- `partial` is a read-only snapshot of the raw top-level inputs unaffected by validation errors. Nested objects are shared. Nested failures exclude the entire affected input. A model-wide error clears partial data. Treat partial values as unvalidated.
- `errors` is a tuple of `ParseError` instances. Each carries a dotted `field` path, an `error` message, a `type` code and the associated `input`. An empty path identifies the whole input.
- `unwrap()` returns the model on success and raises `StringentError` on failure.

A successful result requires a non-null value, empty partial data and no errors. A failed result requires at least one error and a null value. These rules also apply when Pydantic deserializes a result.

A matched format can still fail conversion, for example when a calendar date is invalid. This stops fallback and produces a `parse_conversion` diagnostic in recovery mode.

```python
from stringent import Format, ParsableModel


class Event(ParsableModel):
    parser = Format("{date:ti}")
    date: object


assert Event.try_parse("2024-02-31").errors[0].type == "parse_conversion"
```

## Strict mode and limits

`strict` controls Pydantic type coercion in both APIs. It never switches between a model and a recovery result.

**Continue with `Record` from Raising methods.**

```python
assert not Record.try_parse("Alice | 30", strict=True).ok
assert Record.try_parse('{"name":"Alice","age":30}', strict=True).ok
```

`ParseLimitError` aborts extraction. Recovery returns a `parse_limit` diagnostic. Invalid definitions and missing parsers are programming errors and still raise. See the [exception reference](api-reference.md#exceptions).
