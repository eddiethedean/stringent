# Troubleshooting

## A field contains a parser object

Pydantic treats a parser assigned as a default as a literal value. Move it into `Annotated[Target, Format(...)]`. For standalone input, wrap the annotation in a `TypeAdapter`.

## A string bypasses a custom parser

Subclass `Parser` and implement `_parse(self, value: str)`. The public `parse()` method is final. Use the parser instance as `Annotated` metadata to process strings before Pydantic validates the field. See [custom parsers](../advanced-patterns.md#custom-parsers).

## An integer fails strict validation

A plain capture is text. Use a typed format placeholder or supply a JSON number.

```python
from stringent import Format

assert Format("{quantity}").parse("12") == {"quantity": "12"}
assert Format("{quantity:d}").parse("12") == {"quantity": 12}
```

## A date works in JSON but fails after extraction

With `strict=True`, Pydantic accepts ISO dates in a JSON document. Text captured by a pattern or decoded by `stringent.Json()` is a Python string. Use [native JSON validation](../json-parsing.md) for documents or supply a Python date from a custom parser.

## A JSON object reaches a decoder limit

Reduce nesting or encode unusually large identifiers as quoted strings. Decoder limits end a parser chain even if a later pattern could capture the input as text.

## An optional field disappears

Inspect the dictionary from `Format.parse` before validation. With `"{sku}, {quantity?}"` the input `"MUG-BLU,12"` can become a single SKU. Use `"{sku},{quantity?}"` for both spacings. A broad fallback such as `Format("{sku}")` can also swallow invalid quantities. Use an optional text capture and validate the quantity as an integer. See [optional fields](../format-syntax.md#optional-fields).

## A delimiter occurs inside a value

Use Python’s `csv` module for quoted CSV. For a log format with a known boundary, use [named regex groups](../regex-parsing.md) to specify exactly what each field can contain.

## A later parser never runs

Inspect the output of the first parser directly. Once it returns a dictionary, extraction is complete. Only `ParseMismatch` selects the next parser. Check [regex matching](../regex-parsing.md) if you previously relied on prefix matches.

## An optional pattern reaches its limit

Split ambiguous formats into explicit alternatives, make separators more distinctive, or reduce optional positions. A resource limit aborts the entire chain.
