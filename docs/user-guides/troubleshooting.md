# Troubleshooting

## A field contains a parser object

`ParsableModel` rejects parser defaults. An ordinary `BaseModel` treats them as literal defaults. Move it into `Annotated[Target, Format(...)]`. Use `parser = Format(...)` on a `ParsableModel` to configure the entire model.

## A string bypasses a custom parser

Subclass `Parser` and implement `_parse(self, value: str)`. The public `parse()` method is final. Use the parser instance as `Annotated` metadata to process strings before Pydantic validates the field. See [custom parsers](../advanced-patterns.md#custom-parsers).

## An integer fails strict validation

A plain capture is text. Use a typed format placeholder or supply a JSON number.

```python
from stringent import Format

assert Format("{age}").parse("31") == {"age": "31"}
assert Format("{age:d}").parse("31") == {"age": 31}
```

## An optional field disappears

Inspect the dictionary from `Format.parse` before validation. With `"{name}, {age?}"` the input `"Ada,31"` can become a single name. Use `"{name},{age?}"` for both spacings. A broad fallback such as `Format("{name}")` can also swallow invalid ages. Use an optional text capture and validate the age as an integer. See [optional fields](../format-syntax.md#optional-fields).

## A delimiter occurs inside a value

Use Python’s `csv` module for quoted CSV. For a log format with a known boundary, use [named regex groups](../regex-parsing.md) to specify exactly what each field can contain.

## A later parser never runs

Inspect the output of the first parser directly. Once it returns a dictionary, extraction is complete. Only `ParseMismatch` selects the next parser. Check [regex matching](../regex-parsing.md) if you previously relied on prefix matches.

## An optional pattern reaches its limit

Split ambiguous formats into explicit alternatives, make separators more distinctive, or reduce optional positions. A resource limit aborts the entire chain.
