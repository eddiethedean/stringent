# API reference

Import the public interface from `stringent`. See [generated signatures](signatures.md) for exact types.

## Parsers

| Expression | Behavior |
| --- | --- |
| `Format(pattern)` | Extract typed or optional fields using [format syntax](format-syntax.md). |
| `Json()` | Extract a JSON object, preserving native value types. |
| `Regex(pattern)` | Match the entire trimmed input and extract named captures. |
| `a \| b` | [Try a nonempty sequence](chaining.md) in order, advancing on `ParseMismatch`. |

Built-in parser definitions are frozen. `a | b` creates a new parser that tries the alternatives from left to right. A parser's `parse(value)` returns a dictionary. Passing a non-string directly raises `TypeError`.

```python
from stringent import Format, Json

parser = Json() | Format("event={id:d}")
assert parser.parse("event=7") == {"id": 7}
```

Subclass `Parser` and implement `_parse(self, value: str)` to support composition and Pydantic metadata. The inherited `parse()` method is final and checks the input and return value. See [custom parsers](advanced-patterns.md#custom-parsers).

## Pydantic integration

`Annotated[T, pattern]` extracts strings before validating `T`. Structured inputs pass through. Validation schemas include a string alternative. Serialization schemas describe `T`.

`ParsableModel.parser` is an inherited `ClassVar[Parser | None]`. Set it to enable whole-model extraction. Existing Pydantic methods including `model_validate` and `model_validate_json` remain available.

| Method | Result | Behavior |
| --- | --- | --- |
| `model_validate(data)` | `Self` | Validate text or structured input with Pydantic. |
| `try_validate(data)` | `ParseResult[Self]` | Collect failures and unaffected raw fields. |

Both accept keyword-only `strict` and `context`. Set the model’s `parser` once to define all accepted text formats. Without a parser, inputs go directly to Pydantic.

## Recovery

`ParseResult[T]` provides `ok`, `value`, `partial`, `errors` and `unwrap()`. Use `result.ok` to test success. Implicit truth testing raises `TypeError`. Each `ParseError` exposes `field`, `error`, `type` and `input`. See [error handling](error-handling.md) for examples and raw input semantics.

## Exceptions

| Exception | Meaning |
| --- | --- |
| `StringentError` | Base for Stringent exceptions. Also raised by a failed `unwrap()`. |
| `PatternSyntaxError` | A `ParseConfigError` raised for invalid formats or regexes, including regexes without named captures. |
| `ParseMismatch` | No extraction matched. This is the only fallback signal. |
| `ParseConversionError` | A parser matched but conversion failed. The chain stops. |
| `ParseConfigError` | Invalid parser configuration or output. |
| `ParseLimitError` | JSON nesting exceeded the decoder limit or optional matching exhausted 256 fallback layouts or 32,768 steps. |

`ParseConversionError` and `ParseMismatch` also inherit from `ValueError`. Catch `ParseConfigError` to handle configuration failures, including `PatternSyntaxError`. Pydantic raises its own `ValidationError` when extracted fields fail validation. `try_validate` collects validation errors, conversion failures, mismatches and resource limits. Configuration errors still raise.
