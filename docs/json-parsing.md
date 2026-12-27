# JSON with Pydantic

Choose the API based on where the JSON appears.

| Input | Use |
| --- | --- |
| A complete document | `Model.model_validate_json(raw)` |
| A JSON array of records | `TypeAdapter(list[Model]).validate_json(raw)` |
| One field containing encoded JSON | `pydantic.Json[Model]` |
| A string that could be a JSON object or a text record | <code>stringent.Json() &#124; Format(pattern)</code> |

## Complete documents

Pydantic decodes the document and validates each field. Here a warehouse receives order lines as both scanner strings and structured objects.

```python
from typing import Annotated
from pydantic import BaseModel, Field, PositiveInt, TypeAdapter
from stringent import Format


class OrderLine(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: PositiveInt


ParsedLine = Annotated[OrderLine, Format("{sku} | {quantity}")]

line = OrderLine.model_validate_json('{"sku":"MUG-BLU","quantity":12}')
rows = TypeAdapter(list[ParsedLine]).validate_json(
    '["MUG-BLU | 12", {"sku":"TEA-EARL","quantity":6}]'
)
assert rows == [line, OrderLine(sku="TEA-EARL", quantity=6)]
```

## Encoded fields

Use Pydantic’s `Json[T]` when one field always contains a JSON string. Pydantic decodes it and validates the result as `T`. For an already decoded object, declare the field as `T`.

```python
import pydantic


class CartItem(pydantic.BaseModel):
    sku: str = pydantic.Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: pydantic.PositiveInt


class Envelope(pydantic.BaseModel):
    line: pydantic.Json[CartItem]


envelope = Envelope.model_validate({"line": '{"sku":"MUG-BLU","quantity":12}'})
assert envelope.line == CartItem(sku="MUG-BLU", quantity=12)
```

## Mixed-format records

Use Stringent’s `Json()` when an encoded object is one of several possible text formats. A bare SKU adds one unit to a cart. An encoded object can specify a larger quantity. Try `Json()` first.

Malformed JSON and arrays raise `ParseMismatch`, so the chain tries `Format("{sku}")` next. That pattern captures almost any text. This store accepts only two groups of uppercase letters or digits separated by a hyphen. That rule keeps truncated objects and arrays out of the cart.

```python
from typing import Annotated

from pydantic import BaseModel, Field, PositiveInt, TypeAdapter, ValidationError
from stringent import Format, Json


class CartLine(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: PositiveInt = 1


MixedCartLine = Annotated[CartLine, Json() | Format("{sku}")]
adapter = TypeAdapter(MixedCartLine)
assert adapter.validate_python("MUG-BLU").quantity == 1
assert adapter.validate_python('{"sku":"MUG-BLU","quantity":12}').quantity == 12
assert adapter.validate_python({"sku": "MUG-BLU", "quantity": 12}).quantity == 12

for text, field in [
    ('{"sku":"MUG-BLU","quantity":', "sku"),
    ("[]", "sku"),
    ('{"sku":"MUG-BLU","quantity":"invalid"}', "quantity"),
    ('{"sku":"MUG-BLU","quantity":-1}', "quantity"),
]:
    try:
        adapter.validate_python(text)
    except ValidationError as exc:
        assert exc.errors()[0]["loc"] == (field,)
    else:
        raise AssertionError(f"Unexpected cart line: {text}")
```

Once `Json()` extracts the object, the chain stops. A Pydantic union may try another branch after a validation failure. Use a [parser chain](chaining.md) when a successful extraction must determine the format.

## Strict validation

Pydantic accepts ISO date strings in structured JSON with `strict=True`. A parser returns a Python dictionary, where a strict date field requires a Python date. Typed captures and custom objects retain their Python types. When a record has custom validators, validators inside the parser annotation see `info.mode == "python"`. Structured JSON objects keep JSON mode. If a before-validator supplies Python objects such as dates or existing models, Stringent passes those objects through without serializing them.

```python
from datetime import date
from pydantic import BaseModel, ValidationError
from stringent import Json


class Event(BaseModel):
    day: date


raw = '{"day":"2025-01-01"}'
assert Event.model_validate_json(raw, strict=True).day == date(2025, 1, 1)
try:
    Event.model_validate(Json().parse(raw), strict=True)
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "date_type"
else:
    raise AssertionError("Expected a Python date")
```

## Validation options

**Configure extra fields and aliases on the record model** when the same rules must cover every input. For text inside JSON, even changing `quantity: int` to `quantity: int = 1` can stop per-call options from reaching the extracted fields. The cart above uses a default of one. A nullable field such as `quantity: int | None` also changes this behavior, even when the field is required.

```python
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, TypeAdapter, ValidationError
from stringent import Format


class StockCount(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: NonNegativeInt | None = None


class StrictStockCount(StockCount):
    model_config = ConfigDict(extra="forbid")


pattern = Format("{sku}|{quantity}|{note}")
raw_count = '"MUG-BLU|12|recount"'
loose = TypeAdapter(Annotated[StockCount, pattern])
# With a nullable field the extracted dictionary uses StockCount's own defaults.
assert loose.validate_json(raw_count, extra="forbid").quantity == 12

strict_counts = TypeAdapter(Annotated[StrictStockCount, pattern])
for document in (raw_count, '{"sku":"MUG-BLU","quantity":12,"note":"recount"}'):
    try:
        strict_counts.validate_json(document)
    except ValidationError as exc:
        assert exc.errors()[0]["type"] == "extra_forbidden"
        assert exc.errors()[0]["loc"] == ("note",)
    else:
        raise AssertionError("Unexpected field accepted")
```

| Input reaching the parsed type | `strict` and `context` | Per-call `extra`, `by_alias` and `by_name` |
| --- | --- | --- |
| Text or a dictionary passed to `validate_python` | Preserved | Applied |
| A structured object in a JSON document | Preserved | Applied |
| A text record on the direct validation path, such as a model with only required `int` and `str` fields and no custom validators | Preserved | Applied |
| A text record that requires separate Python validation, for example with defaults, nullable fields, dates, tuples or custom validators | Preserved | The record model’s own settings apply |

Stringent uses Pydantic’s normal validation path for simple required fields and their lists and string-keyed dictionaries. A single field that needs separate validation changes which overrides apply to the entire text record. A mapping field inherits its enclosing model’s configuration on either path.

Pydantic’s `Json[T]` starts a new JSON document even when the outer call uses `validate_python`. Apply the JSON rows of the table to its decoded content. Stringent’s `Json()` is an extractor, so a Python string passed to `validate_python` still uses the first row.

A supplier labels the number of units per pack as `qty`. The same alias works for objects and text. The model rejects unexpected keys in either form.

```python
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from stringent import Format


class PackSize(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_by_alias=True, validate_by_name=False)
    quantity: int = Field(alias="qty")


ParsedPackSize = Annotated[PackSize, Format("qty={qty},{note}") | Format("qty={qty}")]
pack_sizes = TypeAdapter(list[ParsedPackSize])
assert [r.quantity for r in pack_sizes.validate_json('[{"qty":1},"qty=2"]')] == [1, 2]

try:
    pack_sizes.validate_json('[{"qty":1},"qty=2,rush"]')
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == (1, "note")
    assert exc.errors()[0]["type"] == "extra_forbidden"
else:
    raise AssertionError("Unexpected key escaped validation")
```

### Accessing earlier fields

For a JSON string with a custom validator inside the parser annotation, Stringent validates the extracted dictionary in a separate Python call. A validator inside that call cannot see the enclosing field name or earlier fields on the parent through `info.field_name` or `info.data`. Validators on the extracted model still see their own fields. For a check that needs a sibling on the parent, use a field validator on the parent or place `AfterValidator` to the right of the parser.

```python
from typing import Annotated
from pydantic import AfterValidator, BaseModel, PositiveInt, ValidationError, ValidationInfo
from stringent import Format


class Reservation(BaseModel):
    quantity: PositiveInt


def check_capacity(reservation: Reservation, info: ValidationInfo) -> Reservation:
    if reservation.quantity > info.data["capacity"]:
        raise ValueError("Reservation exceeds capacity")
    return reservation


class Booking(BaseModel):
    capacity: int
    reservation: Annotated[Reservation, Format("qty={quantity}"), AfterValidator(check_capacity)]


booking = Booking.model_validate_json('{"capacity":3,"reservation":"qty=2"}')
assert booking.reservation.quantity == 2
try:
    Booking.model_validate_json('{"capacity":3,"reservation":"qty=4"}')
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("reservation",)
else:
    raise AssertionError("Booking exceeds available seats")
```

## Decoder limits

`stringent.Json()` uses `pydantic_core.from_json` with `allow_inf_nan=False`. It requires a complete object. Arrays, primitives, malformed input and unquoted `NaN`, `Infinity` or `-Infinity` raise `ParseMismatch` and permit fallback. Quoted versions are strings.

Excessive nesting raises `ParseLimitError`. A number that the decoder reports as out of range raises `ParseConversionError`. Both stop fallback. Pydantic controls decoder limits. For finite numeric fields, use Pydantic’s `FiniteFloat` to reject overflow to infinity.

See [error handling](error-handling.md) and [FastAPI integration](fastapi-integration.md).
