# Public signatures

Generated from the public exports of `stringent`.

## `Format`

Match named format fields, including optional placeholders such as {city?}.

`Format(pattern: str) -> None`

Inherits [`Parser.parse()`](#parser).

## `Json`

Decode JSON objects. Arrays and scalar values are mismatches.

`Json() -> None`

Inherits [`Parser.parse()`](#parser).

## `ParsableModel`

Set parser on a subclass to accept strings wherever Pydantic validates this model.

### `try_validate(data: Any, *, strict: bool | None = None, context: Any = None) -> ParseResult[Self]`

Run model_validate and collect errors with unaffected raw fields.

## `ParseConfigError`

A parser configuration or return value violates the parser contract.

## `ParseConversionError`

A parser matched input but could not convert its value.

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

Implement `_parse` to extract named fields for direct calls, chains and Annotated.

### `parse(self, value: str) -> dict[str, Any]`

Extract a dictionary from a string. Only ParseMismatch permits fallback.

### `_parse(self, value: str) -> dict[str, Any]`

Return extracted fields or raise ParseMismatch if the input does not match.

## `PatternSyntaxError`

A parser definition is invalid.

## `Regex`

Match the entire trimmed input with a regex containing named groups.

`Regex(pattern: str) -> None`

Inherits [`Parser.parse()`](#parser).

## `StringentError`

Base class for Stringent failures.
