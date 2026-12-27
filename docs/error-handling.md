# Error handling

## Failure matrix

For a configured `ParsableModel`, the method determines how a top-level failure reaches your code.

| Failure | `parser.parse` | `Model.model_validate` | `Model.try_validate` error type |
| --- | --- | --- | --- |
| Unrecognized text | `ParseMismatch` | `ValidationError` | `parse_mismatch` |
| Invalid field | Returns raw fields | `ValidationError` | Pydantic code such as `int_parsing` |
| Failed conversion | `ParseConversionError` | `ValidationError` | `parse_conversion` |
| Resource limit | `ParseLimitError` | `ParseLimitError` | `parse_limit` |
| Invalid parser configuration | `ParseConfigError` | `ParseConfigError` | Raises `ParseConfigError` |

Import `ValidationError` from `pydantic` and the parser exceptions from `stringent`. Nested mismatches and conversion failures appear inside `ValidationError` with their field paths.

Invalid patterns raise `PatternSyntaxError`, a subclass of `ParseConfigError`. This usually happens when you construct the parser. A configuration error raised during extraction also stops chains and Pydantic unions.

## Raising methods

Use `model_validate` for text and structured input. Both raising and recovery methods pass the original input through the same model validators.

```python
from stringent import Format, Json, ParsableModel


class Record(ParsableModel):
    parser = Json() | Format("{name} | {age}")
    name: str
    age: int


assert Record.model_validate("Alice | 30").age == 30
```

**Continue with `Record` from Raising methods to see a mismatch.**

```python
# example: raises ValidationError
Record.model_validate("unknown")
```

**Continue with `Record` to see a field validation failure.**

```python
# example: raises ValidationError
Record.model_validate("Alice | invalid")
```

Inside Pydantic validation a mismatch becomes a `ValidationError` entry with type `parse_mismatch` at the relevant field. Calling `Format("{name} | {age}").parse("unknown")` directly raises `ParseMismatch`.

## Typed recovery

`try_validate` returns `ParseResult[Record]` on both success and failure. Use `if result.ok:` to check success. Testing the result object itself raises `TypeError`.

**Continue with `Record` from Raising methods.**

```python
result = Record.try_validate("Alice | invalid")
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
- `partial` keeps unaffected top-level fields in a read-only mapping. Stringent snapshots mappings before user validators run. For text, it snapshots the dictionary returned by the parser. Nested objects are shared. Nested failures exclude the entire affected input. A model-wide error clears partial data. Treat partial values as unvalidated.
- `errors` is a tuple of `ParseError` instances. Each carries a dotted `field` path, an `error` message, a `type` code and the associated `input`. An empty path identifies the whole input.
- `unwrap()` returns the model on success and raises `StringentError` on failure.

Recovery follows validation aliases back to the original input. If several fields share a parent such as `payload`, a missing or invalid child excludes all of `payload`. Changing Pydantic’s `loc_by_alias` controls how field paths are displayed. With `extra="allow"` and `loc_by_alias=False`, a typed extra may share a diagnostic path with an aliased field. If both contain the same failing object and the error cannot distinguish them, recovery excludes both inputs.

A successful result requires a non-null value, empty partial data and no errors. A failed result requires at least one error and a null value. These rules also apply when Pydantic deserializes a result.

A matched format can still fail conversion, for example when a calendar date is invalid. This stops fallback and produces a `parse_conversion` diagnostic in recovery mode.

```python
from stringent import Format, ParsableModel


class Event(ParsableModel):
    parser = Format("{date:ti}")
    date: object


assert Event.try_validate("2024-02-31").errors[0].type == "parse_conversion"
```

## Strict mode and limits

`strict` controls Pydantic type coercion in both APIs. It never switches between a model and a recovery result.

**Continue with `Record` from Raising methods.**

```python
assert not Record.try_validate("Alice | 30", strict=True).ok
assert Record.try_validate('{"name":"Alice","age":30}', strict=True).ok
```

`ParseLimitError` aborts extraction. Recovery returns a `parse_limit` diagnostic. Invalid parser definitions are programming errors and still raise. See the [exception reference](api-reference.md#exceptions).
