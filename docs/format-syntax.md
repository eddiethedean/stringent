# Format syntax

`Format(pattern)` matches a whole string and returns a dictionary of named fields. Write the separators as they appear in the input. Give each field the name Pydantic expects.

## Text, whitespace and braces

```python
from stringent import Format

assert Format("{key}={value}").parse("  city= Lima  ") == {"key": "city", "value": "Lima"}
assert Format("{{{name}}}").parse("{Ada}") == {"name": "Ada"}
assert Format("{code}:{code}").parse("abc:abc") == {"code": "abc"}
assert Format("{}={value}").parse("city=Lima") == {"value": "Lima"}
```

Stringent trims outer input whitespace and text captures, including text inside bracketed dictionary paths. Spaces in a separator matter. For example, `{sku} | {quantity}` expects spaces around the bar. Double literal braces as `{{` and `}}`. Repeating a name requires matching text. An unnamed capture consumes input without adding a key.

## Delimiters inside values

`Format` treats separators literally. Quotation marks do not protect a comma inside a name. For quoted CSV such as `"Doe, Jane",31`, use Python’s `csv.reader` or `csv.DictReader` first and validate the resulting dictionary with `model_validate`. For irregular spacing around a simple delimiter, omit the spaces in the pattern. Stringent trims the captured text.

## Typed captures

Use `{name:specifier}` to convert during extraction. Plain captures stay strings until model validation. Typed captures are useful when Pydantic runs in strict mode.

| Specifier | Example input | Captured value |
| --- | --- | --- |
| `d`, `n` | `42`, `1,000` | integers `42`, `1000` |
| `b`, `o`, `x` | `101`, `17`, `ff` | integers `5`, `15`, `255` |
| `f`, `g`, `e` | `3.5`, `3.5`, `1.0e3` | floats `3.5`, `3.5`, `1000.0` |
| `%` | `25%` | float `0.25` |
| `w` | `abc_2` | word text `"abc_2"` |
| `ti` | `2024-02-20` | ISO date as a `datetime` at midnight |

```python
from datetime import datetime
from stringent import Format

sample = Format("{date:ti} count={count:d} rate={rate:%}")
assert sample.parse("2024-02-20 count=42 rate=25%") == {
    "date": datetime(2024, 2, 20),
    "count": 42,
    "rate": 0.25,
}
```

Stringent delegates specifiers to [formatparse](https://github.com/eddiethedean/formatparse). A mismatch can trigger [fallback](chaining.md). A matching but impossible date such as `2024-02-31` raises `ParseConversionError` and stops the chain.

## Optional fields

Write `{name?}` to omit a missing or blank field. Give the model a default such as `unit: str | None = None` if validation should accept the omitted key.

Use the same optionality every time you repeat a name. For example, `Format("{code}|{code?}")` raises `PatternSyntaxError` because `code` cannot be both required and optional. Stringent checks the field names that formatparse produces, including alternate spellings such as `{code!s}`. A required text capture keeps an empty string. For example, `Format("{sku} | {quantity?}").parse(" | 42")` returns `{"sku": "", "quantity": "42"}`. An invalid quantity still reaches Pydantic for validation.

A field cannot hold both a value and a nested dictionary. For example, `Format("{line}|{line[quantity]:d}")` raises `PatternSyntaxError`. Give each value its own path, as in `{line[sku]}|{line[quantity]:d}`.

Nested format specifications such as `{line:{quantity:d}}` cannot share a pattern with optional placeholders. Use separate alternatives or bracketed paths such as `{line[quantity]:d}|{tag?}`.

```python
from stringent import Format

address = Format("{street}, {unit?}, {city}")
assert address.parse("27 King Street, Leeds") == {"street": "27 King Street", "city": "Leeds"}
assert address.parse("27 King Street, 4, Leeds")["unit"] == "4"
assert address.parse("27 King Street, , Leeds") == {"street": "27 King Street", "city": "Leeds"}
```

Each shorter layout uses its own separators. For example, `Format("{name} | {title?} / {city?}").parse("Ada | ")` returns `{"name": "Ada"}` because the city is absent and the title is blank.

When the only placeholder is optional, the remaining literal still has to match. For example, `Format("{title?} Smith")` accepts both `"Dr Smith"` and `"Smith"`, and rejects `"Jones"`.

**Watch for silent fallback.** A warehouse import uses a blank quantity for shelves awaiting a stock count. A missing space can change which fields you receive. If the separator fails to match, the shorter layout can consume the entire record. A model with a default quantity could accept that record without reporting an error.

```python
from stringent import Format

spaced = Format("{sku}, {quantity?}")
flexible = Format("{sku},{quantity?}")
print(spaced.parse("MUG-BLU,12"))
print(flexible.parse("MUG-BLU,12")["quantity"])
assert flexible.parse("MUG-BLU, 12") == flexible.parse("MUG-BLU,12")
```

**Output:**
```
{'sku': 'MUG-BLU,12'}
12
```

Only plain `{quantity?}` placeholders enable optional matching. `{quantity?:d}` cannot omit the number. For a typed optional value, try the typed layout first and an explicit shorter layout second.

```python
from stringent import Format

count = Format("{sku} | {quantity:d}") | Format("{sku}")
assert count.parse("MUG-BLU | 12") == {"sku": "MUG-BLU", "quantity": 12}
assert count.parse("MUG-BLU") == {"sku": "MUG-BLU"}
```

The broad second layout also accepts `"MUG-BLU | unknown"` as a SKU. To report an invalid quantity, use `{sku} | {quantity?}` and let Pydantic validate the quantity.

A warehouse export may omit both location fields. A blank SKU still leaves the quantity in its own field, where Pydantic can validate it.

```python
from stringent import Format

stock = Format("{zone?} | {aisle?} / {sku} | {quantity?}")
assert stock.parse(" | 12") == {"sku": "", "quantity": "12"}
assert stock.parse(" | bad") == {"sku": "", "quantity": "bad"}
```

## Ambiguous layouts

Stringent tries the full layout first, then keeps as many fields as possible. When padding could represent either a blank optional field or a blank required field, the blank optional field takes precedence. Earlier optional positions win other ties. Each retained field after the first keeps the separator immediately before it. A numeric suffix alone cannot trigger a conversion failure. Stringent checks the full layout before converting its captures. Searches stop after 256 fallback layouts or 32,768 search steps. Use distinct separators or explicit alternatives to avoid [search limits](error-handling.md#strict-mode-and-limits).
