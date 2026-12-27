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

## `ParseConfigError`

A parser configuration or return value violates the parser contract.

## `ParseConversionError`

A parser matched input but could not convert its value.

## `ParseLimitError`

A parser exceeded its resource limit. Stop all fallback.

## `ParseMismatch`

The input did not match. A chain can try its next parser.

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
