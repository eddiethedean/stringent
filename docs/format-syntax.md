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

Stringent trims outer input whitespace and text captures, including text inside bracketed dictionary paths. Spaces in a separator matter. For example, `{name} | {age}` expects spaces around the bar. Double literal braces as `{{` and `}}`. Repeating a name requires matching text. An unnamed capture consumes input without adding a key.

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

Use the same optionality every time you repeat a name. For example, `Format("{code}|{code?}")` raises `PatternSyntaxError` because `code` cannot be both required and optional. Stringent checks the field names that formatparse produces, including alternate spellings such as `{code!s}`. A required text capture keeps an empty string. For example, `Format("{name} | {age?}").parse(" | 42")` returns `{"name": "", "age": "42"}`. An invalid age still reaches Pydantic for validation.

A field cannot hold both a value and a nested dictionary. For example, `Format("{person}|{person[age]:d}")` raises `PatternSyntaxError`. Give each value its own path, as in `{person[name]}|{person[age]:d}`.

Nested format specifications such as `{person:{age:d}}` cannot share a pattern with optional placeholders. Use separate alternatives or bracketed paths such as `{person[age]:d}|{tag?}`.

```python
from stringent import Format

address = Format("{street}, {unit?}, {city}")
assert address.parse("Main St, London") == {"street": "Main St", "city": "London"}
assert address.parse("Main St, 4, London")["unit"] == "4"
assert address.parse("Main St, , London") == {"street": "Main St", "city": "London"}
```

Each shorter layout uses its own separators. For example, `Format("{name} | {title?} / {city?}").parse("Ada | ")` returns `{"name": "Ada"}` because the city is absent and the title is blank.

When the only placeholder is optional, the remaining literal still has to match. For example, `Format("{title?} Smith")` accepts both `"Dr Smith"` and `"Smith"`, and rejects `"Jones"`.

**Watch for silent fallback.** A missing space can change which fields you receive. If the separator fails to match, the shorter layout can consume the entire record. A model with a default age could accept that record without reporting an error.

```python
from stringent import Format

spaced = Format("{name}, {age?}")
flexible = Format("{name},{age?}")
print(spaced.parse("Ada,31"))
print(flexible.parse("Ada,31")["age"])
assert flexible.parse("Ada, 31") == flexible.parse("Ada,31")
```

**Output:**
```
{'name': 'Ada,31'}
31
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

Stringent tries the full layout first, then keeps as many fields as possible. Earlier optional positions win ties. Each retained field after the first keeps the separator immediately before it. A numeric suffix alone cannot trigger a conversion failure. Stringent checks the full layout before converting its captures. Searches stop after 256 fallback layouts or 32,768 search steps. Use distinct separators or explicit alternatives to avoid [search limits](error-handling.md#strict-mode-and-limits).
