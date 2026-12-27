# API reference

Import the public interface from `stringent`. See [generated signatures](signatures.md) for exact types.

## Parsers

| Expression | Behavior |
| --- | --- |
| `Format(pattern)` | Extract typed or optional fields using [format syntax](format-syntax.md). |
| `Json()` | Decode an object with `pydantic_core.from_json` for mixed-format chains. |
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

`Annotated[T, pattern]` extracts strings into dictionaries before validating `T`. Use a target that accepts a dictionary, such as a Pydantic model or `dict[str, int]`. Structured inputs pass through. Validation schemas include a string alternative. Serialization schemas describe `T`.

Stringent raises `ParseConfigError` during schema construction for known incompatible targets, including scalar aliases, enums, secret strings, paths, sequence types and scalar `RootModel` targets. Custom validators may accept dictionaries even when the final type is scalar. Pydantic checks those inputs at validation time. One example is `Annotated[int, Format("value={value}")]`. To parse a single number, put `Format("value={value}")` on a model with a `value: int` field. If a custom validator already accepts a dictionary, place its `BeforeValidator` metadata to the left of the parser so it receives the extracted fields.

For standalone records, build `adapter = TypeAdapter(Annotated[T, pattern])` once. Use `adapter.validate_python(data)` for strings or structured input and `adapter.validate_json(data)` for complete JSON documents. Both methods accept `strict` and `context`. For text inside JSON, configure extra keys and aliases on the record model. See [validation options](json-parsing.md#validation-options) for the scope of per-call overrides and parent field access. For a field containing encoded JSON, use `pydantic.Json[T]`. See [JSON with Pydantic](json-parsing.md) for strict validation rules. A successful call returns the validated model. Catch Pydantic’s `ValidationError` to [inspect invalid inputs](error-handling.md).

## Exceptions

| Exception | Meaning |
| --- | --- |
| `StringentError` | Base for Stringent exceptions. |
| `PatternSyntaxError` | A `ParseConfigError` raised for invalid formats or regexes, including regexes without named captures. |
| `ParseMismatch` | No extraction matched. This is the only fallback signal. |
| `ParseConversionError` | A parser matched but conversion failed. The chain stops. |
| `ParseConfigError` | Invalid parser configuration or output. |
| `ParseLimitError` | JSON nesting exceeded the decoder limit or optional matching exhausted 256 fallback layouts or 32,768 steps. |

`ParseConversionError` and `ParseMismatch` also inherit from `ValueError`. Catch `ParseConfigError` to handle configuration failures, including `PatternSyntaxError`. During validation, mismatches and conversion failures become Pydantic `ValidationError` entries with codes `parse_mismatch` and `parse_conversion`. Configuration and resource limit exceptions propagate directly.
