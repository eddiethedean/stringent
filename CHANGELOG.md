# Changelog

## 0.4.0 — Unreleased

### Breaking changes

- Python 3.11 is the minimum. Stringent uses Pydantic 2 and formatparse 0.8.8 or newer.
- Import `Format`, `Json`, `Regex` and `Chain` from `stringent`. The lowercase factories, previous pattern class names and `stringent.parser` module have been removed.
- Put field parsers in `Annotated` metadata. A parser assigned as a field default on `ParsableModel` raises `ParseConfigError`. Use the class variable `parser` for a model's input formats. This replaces private flags, the draft `ParseConfig` and `JsonParsableModel`.
- Use Pydantic's `model_validate_json` for JSON documents. Pass `parser=` for a per-call override to `parse` or `try_parse`.
- A chain advances only on `ParseMismatch`. Validation errors keep their field paths. Regexes must match the entire trimmed input.
- `try_parse` and `try_validate` always return a typed `ParseResult`. Check `ok`, call `unwrap()` for the model, and use `partial` and `errors` for failures. `strict` controls Pydantic coercion.
- The development extra has moved to locked uv groups. Use `uv sync --locked --all-groups`.

See the [migration guide](docs/user-guides/migration-guide.md) for replacements and examples.

### Review fixes

- Per-call parsers survive validator retries and stay local to the root call during recursive and reentrant validation.
- Nested key failures now exclude the owning input from partial data, including fields supplied by alias.
- Blank leading optional fields accept tabs and newlines after the delimiter.
- Recovery results support deep copies and Pydantic field defaults while keeping partial mappings read-only.

- Raising and recovery methods apply the same before validators to raw input. Failed built-in conversions raise `ParseConversionError` or return a `parse_conversion` diagnostic.
- Optional layouts respect the format backend's whitespace rules. Recovery keeps valid aliased fields and excludes invalid keys.
- Result construction enforces consistent success and failure states. Partial data is read-only at the top level.
- The source archive includes the test helpers and documentation. CI tests the unpacked archive.

### Improvements

- Reusable parsed types work with ordinary Pydantic models, aliases, lists, unions, forward references and type adapters. Input schemas advertise strings alongside structured values. Output schemas retain the validated types.
- Nested validation preserves strictness and context. JSON and dictionary recovery retain the same unaffected raw fields. An error anywhere in a nested input excludes that input from partial data.
- Built-in parsers are frozen. Format compilation uses bounded caches. Missing and blank optional fields are omitted. Ambiguous matches favor earlier fields and raise `ParseLimitError` after 256 fallback layouts or 32,768 search steps.
- Added typing checks against an installed wheel, property tests, benchmarks, executable documentation, generated signatures and CI for Python 3.11 through 3.14. Documentation builds with Zensical. Releases use PyPI Trusted Publishing.
