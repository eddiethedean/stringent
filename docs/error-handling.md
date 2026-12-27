# Error handling

## Failure matrix

Direct calls to `parser.parse(text)` extract a dictionary. When Pydantic calls a parser during validation, it attaches mismatches and conversion failures to the affected input.

| Failure | Direct extraction | Pydantic validation |
| --- | --- | --- |
| Unrecognized text | `ParseMismatch` | `ValidationError` with `parse_mismatch` |
| Malformed JSON, arrays or primitives in `Json()` | `ParseMismatch` | `ValidationError` with `parse_mismatch` |
| Out-of-range JSON number | `ParseConversionError` | `ValidationError` with `parse_conversion` |
| Excessive JSON nesting | `ParseLimitError` | `ParseLimitError` |
| Invalid field | Returns raw fields | `ValidationError` with a field code such as `int_parsing` |
| Failed conversion | `ParseConversionError` | `ValidationError` with `parse_conversion` |
| Resource limit | `ParseLimitError` | `ParseLimitError` |
| Invalid parser configuration | `ParseConfigError` | `ParseConfigError` |

Pydantic reports its own errors, including `json_invalid`, when decoding a document or a `pydantic.Json[T]` field. The table describes Stringent parsers.

Only `ParseMismatch` advances a [parser chain](chaining.md). Invalid patterns usually raise `PatternSyntaxError`, a subclass of `ParseConfigError`, when the parser is constructed.

## Validation errors

Catch `ValidationError` from Pydantic. Each entry in `exc.errors()` has a location tuple (`loc`), a machine-readable code (`type`) and a message (`msg`). An empty location refers to the whole input. Nested locations include field names and collection indices.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format, Json


class ShipmentLine(BaseModel):
    sku: str
    quantity: int


ParsedShipmentLine = Annotated[ShipmentLine, Json() | Format("{sku} | {quantity}")]
shipment_lines = TypeAdapter(ParsedShipmentLine)

for text in ("--- end of export ---", "MUG-BLU | N/A", "TEA-EARL | 6"):
    try:
        record = shipment_lines.validate_python(text)
    except ValidationError as exc:
        for issue in exc.errors():
            print(issue["loc"], issue["type"])
    else:
        print(record.sku, record.quantity)
```

**Output:**
```
() parse_mismatch
('quantity',) int_parsing
TEA-EARL 6
```

The export footer fails extraction. The second row matches the pattern, but Pydantic cannot convert `N/A` to an integer. The third row produces a validated shipment line. For batches, keep the original row in the caller if you need to inspect or retry it.

## Conversion failures

A typed capture can match a date that does not exist. Conversion then fails before Pydantic validates the fields, and the next parser never runs.

```python
from datetime import datetime
from typing import Annotated
from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format


class Event(BaseModel):
    date: datetime


ParsedEvent = Annotated[Event, Format("{date:ti}") | Format("{date}")]
event_adapter = TypeAdapter(ParsedEvent)

try:
    event_adapter.validate_python("2025-02-29")
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "parse_conversion"
else:
    raise AssertionError("Expected an invalid calendar date")
```

## Strict mode and limits

With `strict=True`, Pydantic requires an integer for `quantity`. A plain format capture gives it a string. A JSON number or a typed `{quantity:d}` capture supplies an integer.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format, Json


class Entry(BaseModel):
    sku: str
    quantity: int


entries = TypeAdapter(Annotated[Entry, Json() | Format("{sku} | {quantity}")])
assert entries.validate_python('{"sku":"MUG-BLU","quantity":12}', strict=True).quantity == 12
try:
    entries.validate_python("MUG-BLU | 12", strict=True)
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "int_type"
else:
    raise AssertionError("Expected strict validation to reject a quantity supplied as text")
```

`ParseLimitError` aborts extraction, including inside a union. Catch it separately if your application can handle excessive JSON nesting or an ambiguous optional layout. Configuration errors also propagate directly. See the [exception reference](api-reference.md#exceptions).
