# Public signatures

Generated from the public exports of `stringent`.

## `Chain`

Try parsers in order until one extracts a dictionary.

`Chain(patterns: tuple[stringent.patterns.Parser, ...]) -> None`

### `parse(self, value: str) -> dict[str, typing.Any]`

Advance only on ParseMismatch. Validation happens after the chain.

## `Format`

Match named format fields, including optional placeholders such as {city?}.

`Format(pattern: str) -> None`

### `parse(self, value: str) -> dict[str, typing.Any]`

Extract fields, trimming strings and omitting blank optional values.

## `Json`

Decode JSON objects. Arrays and scalar values are mismatches.

`Json() -> None`

### `parse(self, value: str) -> dict[str, typing.Any]`

Decode a single object and preserve its JSON value types.

## `ParsableModel`

Set parser on a subclass to accept strings wherever Pydantic validates this model.

### `parse(value: str, *, parser: stringent.patterns.Parser | None = None, strict: bool | None = None, context: Any = None) -> Self`

Extract and validate a string. A per-call parser overrides the model parser.

### `try_parse(value: str, *, parser: stringent.patterns.Parser | None = None, strict: bool | None = None, context: Any = None) -> stringent.recovery.ParseResult[typing.Self]`

Parse a string and return a typed result, retaining unaffected input on failure.

### `try_validate(data: Any, *, strict: bool | None = None, context: Any = None) -> stringent.recovery.ParseResult[typing.Self]`

Validate strings or structured input, collecting errors instead of raising them.

## `ParseConfigError`

A parser is missing or violates the parser contract.

## `ParseConversionError`

A built-in parser matched input but could not convert its value.

## `ParseError`

A diagnostic with a dotted field path. An empty path denotes the whole input.

`ParseError(field: str, error: str, type: str, input: object) -> None`

## `ParseLimitError`

A parser exceeded its resource limit. Stop all fallback.

## `ParseMismatch`

The input did not match. A chain can try its next parser.

## `ParseResult`

A validated value on success or diagnostics and unaffected raw fields on failure.

`ParseResult(value: Optional[~T], partial: collections.abc.Mapping[str, typing.Any], errors: tuple[stringent.recovery.ParseError, ...]) -> None`

### `ok: bool`

Whether validation succeeded.

### `unwrap(self) -> ~T`

Return the validated value or raise StringentError with the first diagnostic.

## `Parser`

Extract named values from a string. Raise ParseMismatch to allow fallback.

### `parse(self, value: str) -> dict[str, typing.Any]`



## `Pattern`

Base for parsers supporting composition and native Pydantic metadata.

### `parse(self, value: str) -> dict[str, typing.Any]`

Return extracted fields or raise ParseMismatch.

## `PatternSyntaxError`

A parser definition is invalid.

## `Regex`

Match the entire trimmed input with a regex containing named groups.

`Regex(pattern: str) -> None`

### `parse(self, value: str) -> dict[str, typing.Any]`

Return trimmed named captures, omitting unmatched optional groups.

## `StringentError`

Base class for Stringent failures.
