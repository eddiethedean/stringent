# API reference

Import the public interface from `stringent`. See [generated signatures](signatures.md) for exact types.

## Parsers

| Constructor | Behavior |
| --- | --- |
| `Format(pattern)` | Extract typed or optional fields using [format syntax](format-syntax.md). |
| `Json()` | Extract a JSON object, preserving native value types. |
| `Regex(pattern)` | Match the entire trimmed input and extract named captures. |
| `Chain(patterns)` | [Try a nonempty sequence](chaining.md) in order, advancing on `ParseMismatch`. |

Built-in parser definitions are frozen. `a | b` creates a new, flattened `Chain` with an immutable tuple of parsers. A parser's `parse(value)` returns a dictionary. Passing a non-string directly raises `TypeError`.

```python
from stringent import Chain, Format, Json

parser = Chain([Json(), Format("event={id:d}")])
assert parser.parse("event=7") == {"id": 7}
```

`Parser` describes the structural extension contract. `Pattern` provides composition and Pydantic metadata hooks. See [custom parsers](advanced-patterns.md#custom-parsers).

## Pydantic integration

`Annotated[T, pattern]` extracts strings before validating `T`. Structured inputs pass through. Validation schemas include a string alternative. Serialization schemas describe `T`.

`ParsableModel.parser` is an inherited `ClassVar[Parser | None]`. Set it to enable whole-model extraction. Existing Pydantic methods including `model_validate` and `model_validate_json` remain available.

| Method | Result | Behavior |
| --- | --- | --- |
| `parse(value, *, parser=None)` | `Self` | Extract a string and validate it. |
| `try_parse(value, *, parser=None)` | `ParseResult[Self]` | Recover from extraction and validation failures. |
| `try_validate(data)` | `ParseResult[Self]` | Recover from mixed inputs, including configured strings. |

All three accept keyword-only `strict` and `context` for Pydantic validation. An explicit parser overrides the class setting for that call. Without either parser, `parse` and `try_parse` raise `ParseConfigError`.

## Recovery

`ParseResult[T]` provides `ok`, `value`, `partial`, `errors` and `unwrap()`. Each `ParseError` exposes `field`, `error`, `type` and `input`. See [error handling](error-handling.md) for examples and raw input semantics.

## Exceptions

| Exception | Meaning |
| --- | --- |
| `StringentError` | Base for Stringent exceptions. Also raised by a failed `unwrap()`. |
| `PatternSyntaxError` | The format or regex could not be compiled, or a regex has no named captures. |
| `ParseMismatch` | No extraction matched. This is the only fallback signal. |
| `ParseConversionError` | A built-in parser matched but conversion failed. The chain stops. |
| `ParseConfigError` | Missing or invalid parser configuration or output. |
| `ParseLimitError` | JSON nesting exceeded the decoder limit or optional matching exhausted 256 fallback layouts or 32,768 steps. |

`PatternSyntaxError`, `ParseConversionError` and `ParseMismatch` also inherit from `ValueError`. Pydantic raises its own `ValidationError` when extracted fields fail validation. The recovery methods collect validation errors, conversion failures, mismatches and resource limits. Configuration errors still raise.
