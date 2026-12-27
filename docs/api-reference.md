# API reference

Import public names from `stringent`. Every built-in parser is immutable and inherits [`Parser.parse()`](#parser). Attach a parser to a type with [`Annotated`](#pydantic-integration) or call `parse` to inspect a dictionary.

## `Format`

`Format(pattern: str) -> None`

Match the whole trimmed string with [named placeholders](format-syntax.md). Plain fields capture text. Typed fields convert during extraction. Blank optional fields disappear from the dictionary.

```python
from stringent import Format

assert Format("{item} x{count:d}").parse("TEA-EARL x3") == {"item": "TEA-EARL", "count": 3}
```

Conflicting capture paths raise `PatternSyntaxError`. A mismatch raises `ParseMismatch`. Failed conversions raise `ParseConversionError`. Ambiguous optional layouts can reach `ParseLimitError`.

## `Regex`

`Regex(pattern: str) -> None`

Match the entire trimmed input. Named groups supply trimmed strings. Unmatched groups are omitted. See [regex parsing](regex-parsing.md).

```python
from stringent import Regex

assert Regex(r"PO-(?P<id>\d+)").parse("PO-80421") == {"id": "80421"}
```

An invalid pattern or one without named groups raises `PatternSyntaxError`. A failed match raises `ParseMismatch`.

## `Json`

`Json() -> None`

Decode a JSON object using `pydantic_core.from_json`. Use this parser for [mixed-format records](json-parsing.md#mixed-format-records).

```python
from stringent import Json

assert Json().parse('{"id":80421}') == {"id": 80421}
```

Malformed input and non-object values raise `ParseMismatch`. Decoder depth and numeric range failures raise `ParseLimitError` and `ParseConversionError` respectively.

## `Parser`

Subclass `Parser` for [custom extraction](advanced-patterns.md#custom-parsers).

### `parse(self, value: str) -> dict[str, Any]`

Call this final method with a string. It returns a dictionary. Passing a different input type raises `TypeError`.

### `_parse(self, value: str) -> dict[str, Any]`

Implement this hook. Return a dictionary or raise `ParseMismatch` to allow fallback. Overriding `parse` or returning a non-dictionary raises `ParseConfigError`.

```python
from stringent import Parser, ParseMismatch


class Handle(Parser):
    def _parse(self, value: str) -> dict[str, str]:
        if not value.startswith("@"):
            raise ParseMismatch("Expected @")
        return {"name": value[1:]}


assert Handle().parse("@ada") == {"name": "ada"}
```

## Parser composition

`a | b` creates a new parser. Only `ParseMismatch` advances the [chain](chaining.md). The first successful extraction wins. If every alternative fails to match, the chain raises `ParseMismatch`.

```python
from stringent import Format, Json

parser = Json() | Format("order={id:d}")
assert parser.parse("order=80421") == parser.parse('{"id":80421}')
```

## Pydantic integration

`Annotated[T, pattern]` extracts strings before validating `T`. Structured inputs pass through. Validation schemas include a string alternative. Serialization schemas describe `T`.

**Invalid scalar target.** Building `TypeAdapter(Annotated[int, Format("value={value}")])` raises `ParseConfigError` because `int` cannot receive the extracted dictionary. Give the capture a model field instead.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format


class Measurement(BaseModel):
    value: int


ParsedMeasurement = Annotated[Measurement, Format("value={value}")]
adapter = TypeAdapter(ParsedMeasurement)
assert adapter.validate_python("value=7").value == 7
assert adapter.validate_json('{"value":7}').value == 7
```

Mappings such as `dict[str, int]` also work. To supply a custom validator that accepts a dictionary, place its `BeforeValidator` to the left of the parser in `Annotated`.

Both adapter methods support `strict` and `context`. Configure extra keys and aliases on the record model for text inside JSON. See [validation options](json-parsing.md#validation-options).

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
