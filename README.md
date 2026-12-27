# Stringent

[![PyPI version](https://img.shields.io/pypi/v/stringent)](https://pypi.org/project/stringent/)
[![Python versions](https://img.shields.io/pypi/pyversions/stringent)](https://pypi.org/project/stringent/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063)](https://docs.pydantic.dev/latest/)
[![Typed](https://img.shields.io/badge/typing-typed-blue)](https://github.com/eddiethedean/stringent/blob/main/stringent/py.typed)
[![CI](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml/badge.svg)](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml)
[![Documentation status](https://readthedocs.org/projects/py-stringent/badge/?version=latest)](https://py-stringent.readthedocs.io/en/latest/)
[![MIT license](https://img.shields.io/badge/license-MIT-yellow)](https://github.com/eddiethedean/stringent/blob/main/LICENSE)

**String pattern parsing for Pydantic.**

Turn strings into validated Pydantic models using format patterns and regular expressions. Compose parsers, handle optional fields, and preserve Pydantic’s validation errors.

`"MUG-BLU | 12"` → `OrderLine(sku='MUG-BLU', quantity=12)`

## Installation

Requires Python 3.11 or later. Pip installs Pydantic 2.14.4 or later and formatparse 0.8.9 or later automatically.

```bash
python -m pip install stringent
```

## Quick start

A warehouse imports order lines from a scanner, a supplier export and a web store. The scanner sends `"MUG-BLU | 12"`, the supplier sends `"TEA-EARL, 6"` and the store sends dictionaries. This warehouse uses two-part product codes (SKUs) such as `MUG-BLU` and requires a positive quantity.

```python
from typing import Annotated

from pydantic import BaseModel, Field, PositiveInt
from stringent import Format


class OrderLine(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: PositiveInt


pattern = Format("{sku} | {quantity}") | Format("{sku}, {quantity}")
ParsedOrderLine = Annotated[OrderLine, pattern]


class Order(BaseModel):
    lines: list[ParsedOrderLine]


order = Order.model_validate(
    {
        "lines": [
            "MUG-BLU | 12",
            "TEA-EARL, 6",
            {"sku": "FILTER-02", "quantity": 4},
        ]
    }
)
print(sum(line.quantity for line in order.lines), "units to pick")
```

**Output:**
```
22 units to pick
```

The `|` between parsers tries formats from left to right. Inside the quotes it is a literal delimiter. `Format` captures `"12"` as text and Pydantic converts it to an integer. A dictionary goes straight to Pydantic.

## Reuse the same type

| Task | Example |
| --- | --- |
| Define the type | `ParsedOrderLine = Annotated[OrderLine, pattern]` |
| Validate one record | `TypeAdapter(ParsedOrderLine)` |
| Validate a list | `TypeAdapter(list[ParsedOrderLine])` |
| Declare a model field | `replacement: ParsedOrderLine` |
| Inspect captures | `pattern.parse(text)` |

**Continue with `ParsedOrderLine` from Quick start.**

```python
from pydantic import TypeAdapter

lines = TypeAdapter(ParsedOrderLine)
assert lines.validate_python("MUG-BLU, 12") == lines.validate_python(
    {"sku": "MUG-BLU", "quantity": 12}
)
```

## Why Stringent?

If you only need to split one record, `parse`, `formatparse`, or Python’s `re` may be enough. Stringent helps when **the same Pydantic type should accept both text and structured data** wherever you use it.

| Approach | What you get | What Stringent adds |
| --- | --- | --- |
| `parse` or `formatparse` | Named values from a format string | `Format` uses `formatparse` and passes the fields to Pydantic during validation. |
| Python’s `re` | A match with named captures | `Regex` maps captures to model fields and reports a mismatch at the input’s location. |
| Pydantic’s `Field(pattern=...)` | A string that satisfies a regex constraint | `Regex` can turn one string into several independently validated fields. |
| A custom Pydantic validator | Reusable input logic with `Annotated` and `BeforeValidator` | Chain parsers with `\|`. Only `ParseMismatch` advances the chain. |

Stringent also includes strings in the generated input schema for parsed models and fields. Pydantic’s `ValidationError` preserves field names and list indices when validation fails.

## Common patterns

| Feature | Example | Behavior |
| --- | --- | --- |
| Named fields | `Format("{sku}, {quantity}")` | Captures text by field name |
| Typed fields | `Format("{sku}, {quantity:d}")` | Extracts an integer quantity |
| Optional fields | `Format("{sku}, {quantity}, {lot?}")` | Omits a missing or blank lot number |
| JSON objects | `Json()` | Decodes a JSON object string |
| Regular expressions | `Regex(r"PO-(?P<number>\d+)")` | Matches the entire trimmed input |
| Multiple formats | `Json() \| Format("{sku}, {quantity}")` | Tries JSON first |
| Reusable types | `Annotated[OrderLine, pattern]` | Parses a field before validation |
| Collections | `list[ParsedOrderLine]` | Validates each item independently |

Import `Format`, `Json` and `Regex` from `stringent`. Give optional fields a default such as `lot: str | None = None`.

```python
from stringent import Format, Json, Regex

assert Json().parse('{"sku":"MUG-BLU","quantity":12}')["quantity"] == 12
assert Format("{sku},{quantity},{lot?}").parse("MUG-BLU,12") == {"sku": "MUG-BLU", "quantity": "12"}
assert Regex(r"PO-(?P<number>\d+)").parse("PO-80421") == {"number": "80421"}
```

Spaces in separators matter. Use `"{sku},{quantity}"` for both `"TEA-EARL,6"` and `"TEA-EARL, 6"`. See [format syntax](https://py-stringent.readthedocs.io/en/latest/format-syntax/#optional-fields) for missing values.

## Validation errors

The first successful extraction wins. Here the supplier sends a zero quantity on the second line. Pydantic enforces `PositiveInt` and identifies the line to correct.

**Continue with `Order` from Quick start.**

```python
from pydantic import ValidationError

try:
    Order.model_validate({"lines": ["MUG-BLU | 12", "TEA-EARL, 0"]})
except ValidationError as exc:
    issue = exc.errors()[0]
    print(issue["loc"], issue["msg"])
```

**Output:**
```
('lines', 1, 'quantity') Input should be greater than 0
```

See the [failure matrix](https://py-stringent.readthedocs.io/en/latest/error-handling/#failure-matrix) for error codes. `ParseLimitError` and `ParseConfigError` propagate separately.

## JSON input

Use `model_validate_json()` for documents, `pydantic.Json[T]` for encoded fields and `stringent.Json()` in a chain for mixed text formats.

**Set extra-field and alias rules on the record model** when they must apply to every input. Adding a default or allowing `None` on an integer field can change whether per-call overrides reach text records inside JSON. See [validation options](https://py-stringent.readthedocs.io/en/latest/json-parsing/#validation-options).

## Documentation

Start with the [six practical recipes](https://py-stringent.readthedocs.io/en/latest/recipes/) for logs, API requests, environment settings, batches, nested records and shared types.

- [Quick reference](https://py-stringent.readthedocs.io/en/latest/user-guides/quick-reference/) and [troubleshooting](https://py-stringent.readthedocs.io/en/latest/user-guides/troubleshooting/)
- [Format syntax](https://py-stringent.readthedocs.io/en/latest/format-syntax/), [parser chains](https://py-stringent.readthedocs.io/en/latest/chaining/) and [best practices](https://py-stringent.readthedocs.io/en/latest/user-guides/best-practices/)
- [Getting started](https://py-stringent.readthedocs.io/en/latest/getting-started/) and [fields and collections](https://py-stringent.readthedocs.io/en/latest/basic-usage/)
- [JSON](https://py-stringent.readthedocs.io/en/latest/json-parsing/), [regex](https://py-stringent.readthedocs.io/en/latest/regex-parsing/) and [custom parsers](https://py-stringent.readthedocs.io/en/latest/advanced-patterns/#custom-parsers)
- [Error handling](https://py-stringent.readthedocs.io/en/latest/error-handling/) and [FastAPI integration](https://py-stringent.readthedocs.io/en/latest/fastapi-integration/)
- [API reference](https://py-stringent.readthedocs.io/en/latest/api-reference/)

Upgrading? See the [0.4.0 migration guide](https://py-stringent.readthedocs.io/en/latest/user-guides/migration-guide/) and [changelog](https://github.com/eddiethedean/stringent/blob/main/CHANGELOG.md).

## Contributing and license

See the [roadmap to 1.0.0](https://github.com/eddiethedean/stringent/blob/main/ROADMAP.md) for planned improvements and release criteria.

Contributions are welcome. The [contributor guide](https://github.com/eddiethedean/stringent/blob/main/CONTRIBUTING.md) covers setup, tests and benchmarks.

Stringent uses [formatparse](https://pypi.org/project/formatparse/) and [Pydantic](https://pydantic.dev/). Released under the [MIT license](https://github.com/eddiethedean/stringent/blob/main/LICENSE) by Odos Matthews.
