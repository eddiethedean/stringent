# Parser chains

Use `|` when several input formats describe the same fields. A warehouse can accept scanner records and supplier exports with one annotation. Put specific parsers first.

```python
from stringent import Format

scanner = Format("{sku} | {quantity}")
supplier = Format("{sku}, {quantity}")
parser = scanner | supplier
assert parser.parse("MUG-BLU | 12")["quantity"] == "12"
print(dict(sorted(parser.parse("MUG-BLU, 12").items())))
```

**Output:**
```
{'quantity': '12', 'sku': 'MUG-BLU'}
```

If the same field also accepts encoded JSON objects, prepend `Json()` to the chain. This lets JSON numbers retain their types before a general pattern can capture them as text. See [mixed-format records](json-parsing.md#mixed-format-records).

## When fallback stops

Only `ParseMismatch` advances the chain. Once extraction succeeds, Pydantic validates the resulting dictionary once. A validation failure ends that attempt, even if a later parser could interpret the text differently.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format


class Order(BaseModel):
    id: int


ParsedOrder = Annotated[Order, Format("{id}") | Format("order={id:d}")]
orders = TypeAdapter(ParsedOrder)

try:
    orders.validate_python("order=80421")
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("id",)
else:
    raise AssertionError("Expected the first parser to capture the entire string")


ordered = TypeAdapter(Annotated[Order, Format("order={id:d}") | Format("{id}")])

assert ordered.validate_python("order=80421") == ordered.validate_python("80421")
```

Putting `Format("order={id:d}")` first lets both `"order=80421"` and `"80421"` validate. Conversion failures and resource limits also stop the chain. See [error handling](error-handling.md) for diagnostics and [union types](advanced-patterns.md#union-types) for a different way to select between models.

## Next steps

Try [JSON objects](json-parsing.md) or [regex captures](regex-parsing.md).
