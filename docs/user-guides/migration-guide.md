# Migrating from 0.3.1 to 0.4.0

Stringent 0.4.0 requires Python 3.11+, Pydantic 2.14.4+ and formatparse 0.8.9+. Import parsers from `stringent`. Upgrade the model definitions and their callers together.

## Configure parsing where the text arrives

Replace model-level parser declarations with `Annotated[Model, pattern]`. Use that type for fields and collection items. For standalone records, create a `TypeAdapter` for the same annotation. The original model still accepts its ordinary structured inputs. Use `|` to combine alternatives in order. Give a field a real default only when omission is valid.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format, Json


class OrderLine(BaseModel):
    sku: str
    quantity: int


class Order(BaseModel):
    id: int
    line: Annotated[OrderLine, Format("{sku} | {quantity}")]


ParsedOrder = Annotated[Order, Json() | Format("{id}::{line}")]
orders = TypeAdapter(ParsedOrder)

assert orders.validate_python("80421::MUG-BLU | 12").line.quantity == 12
```

## Use Pydantic validation errors

Call `orders.validate_python(data)` for both strings and dictionaries. For JSON documents use `orders.validate_json(data)`. The `strict` option controls type coercion. If you pass `extra`, `by_alias` or `by_name` to a JSON validation call, move rules that must cover embedded text records into the record model’s `ConfigDict`. See [validation options](../json-parsing.md#validation-options).

Replace result checks with `try` and `except ValidationError`. A successful call returns a model. On failure, `exc.errors()` lists the problems and their locations. If you need the original record for a retry, keep it in the caller. Validators can transform input, so an error location cannot reliably identify which raw values are safe to reuse.

**Continue with `orders` from the first example.**

```python
from pydantic import ValidationError

try:
    orders.validate_python("80421::MUG-BLU | unknown")
except ValidationError as exc:
    print(exc.errors()[0]["loc"])
```

**Output:**
```
('line', 'quantity')
```

## Update custom parsers and exception handling

Implement `_parse(self, value: str)` on a `Parser` subclass. Move extraction logic into that hook and return a dictionary. The inherited `parse()` method is final. See the [custom parser example](../advanced-patterns.md#custom-parsers).

Catch `PatternSyntaxError` for an invalid format or regex. Its parent is now `ParseConfigError`, and a `ValueError` handler no longer catches it. Configuration errors propagate even when a Pydantic union has another branch that accepts the input.

## Choose the JSON entry point

Use `pydantic.Json[T]` for an encoded field and `model_validate_json` for a complete document. Keep `stringent.Json()` in a chain if a string can also match a text pattern. A successful extraction supplies Python values, so strict validation of a date requires a date object.

Stringent now uses Pydantic’s JSON decoder. Check unusually deep objects, large integers and malformed Unicode against the new decoder limits. Excessive nesting raises `ParseLimitError`. An out-of-range number raises `ParseConversionError`. Neither advances a parser chain. See [JSON with Pydantic](../json-parsing.md).

## Audit fallback assumptions

Regexes match the entire trimmed string. Chains stop after the first successful extraction, even if validation fails. Only `ParseMismatch` advances the chain. Search limits abort fallback. See [error handling](../error-handling.md) for details.
