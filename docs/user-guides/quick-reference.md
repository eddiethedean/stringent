# Quick reference

Import `Format`, `Regex` and `Json` from `stringent`. Use [`Annotated`](../getting-started.md) to reuse a pattern on a model field or with a Pydantic `TypeAdapter`.

## Common expressions

| Task | Expression |
| --- | --- |
| [Capture text](../format-syntax.md) | `Format("{sku}")` |
| [Capture an integer](../format-syntax.md#typed-captures) | `Format("{quantity:d}")` |
| [Allow an uncounted SKU](../format-syntax.md#optional-fields) | `Format("{sku},{quantity?}")` |
| [Extract a named group](../regex-parsing.md) | `Regex(r"PO-(?P<number>\d+)")` |
| [Try JSON first](../chaining.md) | <code>Json() &#124; Format("{sku}")</code> |
| Inspect fields | `pattern.parse(text)` |
| Validate a record | `adapter.validate_python(text)` |
| [Validate a document](../json-parsing.md) | `adapter.validate_json(raw)` |
| [Validate a list](../basic-usage.md#validate-a-collection) | `TypeAdapter(list[ParsedStockCount]).validate_python(rows)` |
| [Inspect errors](../error-handling.md) | `exc.errors()` |

A warehouse count sheet lists one SKU per row. A missing count means the shelf still needs checking. Zero means the shelf is empty. Negative counts fail validation.

```python
from typing import Annotated
from pydantic import BaseModel, Field, NonNegativeInt, TypeAdapter
from stringent import Format


class StockCount(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: NonNegativeInt | None = None


pattern = Format("{sku},{quantity?}")
ParsedStockCount = Annotated[StockCount, pattern]
adapter = TypeAdapter(ParsedStockCount)
text = "MUG-BLU,12"
raw = '{"sku":"MUG-BLU","quantity":12}'
rows = [text, "TEA-EARL", "FILTER-02,0"]
assert pattern.parse(text)["quantity"] == "12"
assert adapter.validate_python(text) == adapter.validate_json(raw)
counts = TypeAdapter(list[ParsedStockCount]).validate_python(rows)
assert counts[1].quantity is None
assert counts[2].quantity == 0
```

## Exceptions

| Direct extraction | During validation |
| --- | --- |
| `ParseMismatch` | `ValidationError` with `parse_mismatch` |
| `ParseConversionError` | `ValidationError` with `parse_conversion` |
| `ParseLimitError` | Propagates directly |
| `ParseConfigError` including `PatternSyntaxError` | Propagates directly |

Only `ParseMismatch` allows fallback. See the [API reference](../api-reference.md#exceptions) or [troubleshooting](troubleshooting.md).
