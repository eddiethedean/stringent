# Changelog

## 0.4.0

### Breaking changes

- Python 3.11 is the minimum. Stringent requires Pydantic 2.5+ and formatparse 0.8.9+. Pydantic 2.5 preserves parser exceptions during union validation.
- Import `Format`, `Json` and `Regex` from `stringent`. Compose parsers with `|`. Implement `_parse()` on a `Parser` subclass for custom extraction. The public `parse()` method is final and checks all inputs and results.
- `PatternSyntaxError` now inherits from `ParseConfigError`. Catch it explicitly or through that base class. It no longer inherits from `ValueError`.
- Use `Annotated` for fields and the `parser` class variable on `ParsableModel` for whole records. Declare accepted formats once.
- Parser targets must accept dictionaries. Incompatible scalar aliases, literals and sequence targets raise `ParseConfigError` during schema construction. Conflicting capture paths, mixed required and optional uses of one field, and nested specifications combined with optional fields raise `PatternSyntaxError`.
- Use Pydantic’s `model_validate` for both strings and dictionaries, and `model_validate_json` for JSON documents. Direct parser calls extract dictionaries.
- A chain advances only on `ParseMismatch`. Validation errors keep their field paths. Regexes must match the entire trimmed input.
- Removed recovery, `try_validate()`, `ParseResult` and `ParseError`. Catch Pydantic’s `ValidationError` and use `exc.errors()` for field paths and codes. Applications that need the original input must retain it themselves.
- The development extra has moved to locked uv groups. Use `uv sync --locked --all-groups`.

See the [migration guide](docs/user-guides/migration-guide.md) for replacements and examples.

### Improvements

- Reusable parsed types work with ordinary Pydantic models, aliases, lists, unions, forward references and type adapters. Input schemas advertise strings alongside structured values. Output schemas retain the validated types.
- Nested validation preserves strictness and context, including Pydantic’s strict JSON handling of dates, datetimes and UUIDs. Union errors use Pydantic’s native branch locations, including in FastAPI requests.
- Conversion failures stop fallback and become `parse_conversion` validation errors. Oversized repetition counts and excessive nesting in regexes raise `PatternSyntaxError`. Unquoted JSON constants such as `NaN` cause a mismatch.
- Optional layouts preserve delimiters, handle equivalent whitespace and defer conversion until a complete layout matches.
- FastAPI examples use FastAPI 0.169.0 or later with HTTPX2. CI tests the unpacked source distribution and an installed wheel.
- Built-in parsers are frozen. Format compilation uses bounded caches. Missing and blank optional fields are omitted. Ambiguous matches favor earlier fields and raise `ParseLimitError` after 256 fallback layouts or 32,768 search steps.
- Added typing checks against an installed wheel, property tests, benchmarks, executable documentation, generated signatures and CI for Python 3.11 through 3.14. Documentation builds with Zensical. Releases use PyPI Trusted Publishing.
