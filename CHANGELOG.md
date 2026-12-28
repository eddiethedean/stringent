# Changelog

## 0.4.0

### Breaking changes

- Simple text records inside JSON retain Pydantic’s union scoring and per-call validation options. Targets with dates or custom validators use separate Python validation. For overlapping models with a shared format, put the parser around the union. Calls preserve `strict` and `context`. Configure extra keys and aliases on the model for embedded text. Parent field checks belong outside extraction. See [validation options](docs/json-parsing.md#validation-options).
- `Json()` uses `pydantic_core.from_json` for object extraction. Pydantic’s nesting, number and Unicode rules replace the standard library decoder’s limits. Excessive nesting and out-of-range numbers stop fallback. Use `pydantic.Json[T]` for encoded fields that always contain JSON.
- Python 3.11 is the minimum. Stringent requires Pydantic 2.14.4+ and formatparse 0.8.9+. The Pydantic minimum protects smart union selection for structured JSON.
- Import `Format`, `Json` and `Regex` from `stringent`. Compose parsers with `|`. Implement `_parse()` on a `Parser` subclass for custom extraction. The public `parse()` method is final and checks all inputs and results.
- `PatternSyntaxError` now inherits from `ParseConfigError`. Catch it explicitly or through that base class. It no longer inherits from `ValueError`.
- Removed `ParsableModel` and its class-level parser. Declare `Annotated[Model, pattern]` once and reuse it for fields, collection items and standalone records.
- Parser targets must accept dictionaries. Incompatible scalar aliases, literals and sequence targets raise `ParseConfigError` during schema construction. Conflicting capture paths, mixed required and optional uses of one field, and nested specifications combined with optional fields raise `PatternSyntaxError`.
- Use a Pydantic `TypeAdapter` with `validate_python` for standalone strings and dictionaries, and `validate_json` for JSON documents. Direct parser calls extract dictionaries.
- A chain advances only on `ParseMismatch`. Validation errors keep their field paths. Regexes must match the entire trimmed input.
- Removed recovery, `try_validate()`, `ParseResult` and `ParseError`. Catch Pydantic’s `ValidationError` and use `exc.errors()` for field paths and codes. Applications that need the original input must retain it themselves.
- The development extra has moved to locked uv groups. Use `uv sync --locked --all-groups`.

See the [migration guide](docs/user-guides/migration-guide.md) for replacements and examples.

### Improvements

- Extracted records use Python validation even inside JSON documents. Pydantic instance checks and mode-sensitive validators see the original captures.
- Blank required fields retain their separators even when multiple omitted fields reuse the same separator. Invalid adjacent values reach the correct field validator.
- Optional patterns share a cached layout built with Python’s `string.Formatter`. Escaped braces, conversion flags and empty format specifications retain their original spelling.
- Use Pydantic’s `Tag` to label union errors, including alternatives that validate the same model.
- Reusing a parsed model keeps its schema stable. Validation schemas retain nested string alternatives and fields on models with after-validators.
- Parsed types validate extracted dictionaries as Python input, preserving nested typed captures and custom objects. Structured JSON retains its strict JSON rules. Bracketed captures trim text at every depth.
- Reusable parsed types work with ordinary Pydantic models, aliases, lists, unions, forward references and type adapters. Input schemas advertise strings alongside structured values. Output schemas retain the validated types.
- Nested validation preserves strictness and context, including Pydantic’s strict JSON handling of dates, datetimes and UUIDs. Union errors use Pydantic’s native branch locations, including in FastAPI requests.
- Conversion failures stop fallback and become `parse_conversion` validation errors. Oversized repetition counts and excessive nesting in regexes raise `PatternSyntaxError`. Unquoted JSON constants such as `NaN` cause a mismatch.
- Optional layouts preserve delimiters, handle equivalent whitespace and defer conversion until a complete layout matches.
- FastAPI examples use FastAPI 0.169.0 or later with HTTPX2. CI tests the unpacked source distribution and an installed wheel.
- Built-in parsers are frozen. Format compilation uses bounded caches. Missing and blank optional fields are omitted. Ambiguous matches favor earlier fields and raise `ParseLimitError` after 256 fallback layouts or 32,768 search steps.
- Added typing checks against an installed wheel, property tests, benchmarks, executable documentation, generated signatures and CI for Python 3.11 through 3.14. Documentation builds with Zensical. Releases use PyPI Trusted Publishing.
