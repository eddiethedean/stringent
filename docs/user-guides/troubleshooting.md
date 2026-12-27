# Troubleshooting

## A field contains a parser object

`ParsableModel` rejects parser defaults. An ordinary `BaseModel` treats them as literal defaults. Move it into `Annotated[Target, Format(...)]`. Use `parser = Format(...)` on a `ParsableModel` to configure the entire model.

## A string bypasses a custom parser

A structural `Parser` may be used as a model parser or inside `Chain`. Subclass `Pattern` to use a custom parser directly as Pydantic metadata. See [custom parsers](../advanced-patterns.md#custom-parsers).

## An integer fails strict validation

A plain capture is text. Use a typed format placeholder or supply a JSON number.

```python
from stringent import Format

assert Format("{age}").parse("31") == {"age": "31"}
assert Format("{age:d}").parse("31") == {"age": 31}
```

## A later parser never runs

Inspect the output of the first parser directly. Once it returns a dictionary, extraction is complete. Only `ParseMismatch` selects the next parser. Check [regex matching](../regex-parsing.md) if you previously relied on prefix matches.

## An optional pattern reaches its limit

Split ambiguous formats into explicit alternatives, make separators more distinctive, or reduce optional positions. A resource limit aborts the entire chain.
