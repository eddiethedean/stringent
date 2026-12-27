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

Stringent trims outer input whitespace and text captures. Spaces in a separator matter. For example, `{name} | {age}` expects spaces around the bar. Double literal braces as `{{` and `}}`. Repeating a name requires matching text. An unnamed capture consumes input without adding a key.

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

```python
from stringent import Format

address = Format("{street}, {unit?}, {city}")
assert address.parse("Main St, London") == {"street": "Main St", "city": "London"}
assert address.parse("Main St, 4, London")["unit"] == "4"
assert address.parse("Main St, , London") == {"street": "Main St", "city": "London"}
```

Only plain `{name?}` placeholders enable optional matching. `{age?:d}` cannot omit the number. For a typed optional value, try the typed layout first and an explicit shorter layout second.

```python
from stringent import Format

person = Format("{name} | {age:d}") | Format("{name}")
assert person.parse("Ada | 31") == {"name": "Ada", "age": 31}
assert person.parse("Ada") == {"name": "Ada"}
```

The broad second layout also accepts `"Ada | unknown"` as a name. To report an invalid age, use `{name} | {age?}` and let Pydantic validate the age.

## Ambiguous layouts

Stringent tries the full layout first, then keeps as many fields as possible. Earlier optional positions win ties. Each retained field after the first keeps the separator immediately before it. Searches stop after 256 fallback layouts or 32,768 search steps. Use distinct separators or explicit alternatives to avoid [search limits](error-handling.md#strict-mode-and-limits).
