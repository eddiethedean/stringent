# Public signatures

Generated from the public exports of `stringent`.

## `Format`

Match named format fields, including optional placeholders such as {city?}.

`Format(pattern: str) -> None`

### `parse(self, value: str) -> dict[str, Any]`

Extract fields, trimming strings and omitting blank optional values.

## `Json`

Decode JSON objects. Arrays and scalar values are mismatches.

`Json() -> None`

### `parse(self, value: str) -> dict[str, Any]`

Decode a single object and preserve its JSON value types.

## `ParsableModel`

Set parser on a subclass to accept strings wherever Pydantic validates this model.

### `try_validate(data: Any, *, strict: bool | None = None, context: Any = None) -> ParseResult[Self]`

Run model_validate and collect errors with unaffected raw fields.

## `ParseConfigError`

A parser configuration or return value violates the parser contract.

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

`ParseResult(value: Optional[T], partial: Mapping[str, Any], errors: tuple[ParseError, ...]) -> None`

### `ok: bool`

Whether validation succeeded.

### `unwrap(self) -> T`

Return the validated value or raise StringentError with the first diagnostic.

## `Parser`

Subclass to extract named fields and use the parser in chains and Annotated.

### `parse(self, value: str) -> dict[str, Any]`

Return extracted fields or raise ParseMismatch.

## `PatternSyntaxError`

A parser definition is invalid.

## `Regex`

Match the entire trimmed input with a regex containing named groups.

`Regex(pattern: str) -> None`

### `parse(self, value: str) -> dict[str, Any]`

Return trimmed named captures, omitting unmatched optional groups.

## `StringentError`

Base class for Stringent failures.
