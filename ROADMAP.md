# Stringent roadmap

**String parsing for Pydantic.** Define how a string becomes model fields once, then use the same type in a request, a collection, or a standalone validation call.

The [0.4.0 interface](CHANGELOG.md) is the starting point. The milestones below describe the proposed order of work. There are no target dates.

**Required** deliverables determine whether a release is ready. **Conditional** enhancements can ship later. Every milestone through 1.0.0 can ship even if all six upstream proposals remain open.

## Upstream dependencies

Stringent requires formatparse 0.8.9 or later. Keep that minimum until a published feature provides enough benefit to adopt it. If we adopt a feature that requires a newer version, raise the declared minimum, document the change and test against that minimum. Avoid duplicating complex formatparse internals in Stringent.

The fallback column describes what ships if an upstream feature is unavailable. It does not require maintaining two implementations after adoption.

| Phase | formatparse proposal | Fallback |
| --- | --- | --- |
| 0.5.0 | [#243 Structured capture metadata](https://github.com/eddiethedean/formatparse/issues/243) | Use original names from `field_constraints` and check only paths we can identify reliably. |
| 0.6.0 | [#241 Nested capture spans](https://github.com/eddiethedean/formatparse/issues/241) | Report the Pydantic field path when the original character offsets are unknown. |
| 0.6.0 | [#242 Repeated capture spans](https://github.com/eddiethedean/formatparse/issues/242) | Show only verified positions. Omit the position if the failing occurrence is ambiguous. |
| 0.6.0 | [#244 Conversion error metadata](https://github.com/eddiethedean/formatparse/issues/244) | Preserve `ParseConversionError` and the `parse_conversion` validation code without guessing the capture. |
| 0.8.0 | [#245 Per-record batch failures](https://github.com/eddiethedean/formatparse/issues/245) | Continue validating collections with Pydantic’s `TypeAdapter`. |
| 0.8.0 | [#240 Native optional fields](https://github.com/eddiethedean/formatparse/issues/240) | Retain Stringent’s bounded search over optional layouts. |

## 0.4.0 — Establish the parsing contract

**Required**

- Distinguish a blank capture, an omitted field and a mismatch. Compare optional matching with explicit alternatives in regression tests.
- Reject conflicting uses of a capture name, incompatible scalar targets and invalid regexes during configuration. Verify the resulting configuration errors.
- Run the core suite with formatparse 0.8.9 and the minimum supported Pydantic version.

**Conditional** — None.

## 0.5.0 — Check patterns against models

**Required**

- Extend [definition-time syntax checks](https://github.com/eddiethedean/stringent/issues/3) with opt-in checks for whole models and `Annotated` fields. Compare known `Format` captures and named `Regex` groups with model fields and validation aliases. Keep literal dotted names distinct from bracketed paths.
- Show the capture, target model and likely correction for typos such as `{agge}` in [configuration diagnostics](https://github.com/eddiethedean/stringent/issues/4). Skip conclusions that depend on dynamic JSON keys, custom parsers or validators.
- Document `{person[name]}|{person[age]}` as the preferred way to extract nested dictionaries. Normalize nested results into dictionaries, trim text at every depth and preserve Pydantic’s nested error paths.
- Add a keyword-only `case_sensitive` option to `Format`. Keep the default case-insensitive. Test both settings across full patterns, optional layouts and suffix checks.

**Conditional** — Use structured metadata (#243) to extend definition-time checks to nested paths that existing field names cannot describe reliably.

## 0.6.0 — Explain parser selection and field errors

**Required**

- Provide opt-in [chain diagnostics](https://github.com/eddiethedean/stringent/issues/5) during the actual validation call. Show which alternatives missed, where extraction succeeded and whether validation failed afterward.
- Distinguish mismatches, conversion failures, resource limits and nested validation errors. Preserve Pydantic locations and codes. Never rerun a parser, change which parser wins or copy raw input into new messages.
- Show reliable capture positions in the original input, accounting for trimmed padding and Unicode characters. Omit uncertain positions.

**Conditional** — Use upstream spans to locate nested fields (#241) and every repeated occurrence (#242). Include capture identities and positions in conversion diagnostics when formatparse supplies them (#244).

## 0.7.0 — Publish a tested cookbook

**Required**

- Build a [cookbook](https://github.com/eddiethedean/stringent/issues/23) around mixed text and dictionaries in requests, multiline logs and per-row handling of Pydantic’s `ValidationError`.
- Show nested models, custom date formats, multiline and indented blocks, numeric lookarounds, width and precision. Explain when typed captures help strict validation and when leaving text for Pydantic gives a better field error.
- Run each recipe independently in CI. Include a failure case and explain when to use a built-in parser, a Pydantic validator or a custom `Parser`.

**Conditional** — None. All recipes must work with the declared minimum dependencies.

## 0.8.0 — Measure real workloads

**Required**

- Extend the [benchmarks](https://github.com/eddiethedean/stringent/issues/20) to reproduce throughput and peak memory measurements across releases on the same machine. Keep timing thresholds off shared runners.
- Profile [mixed batches](https://github.com/eddiethedean/stringent/issues/10) with cold and warm caches, nested models, mismatches and validation failures. Compare `TypeAdapter(list[Model])` with formatparse batch extraction plus validation on supported inputs.
- Establish a baseline for Stringent’s bounded optional matching against explicit alternatives.

**Conditional**

- Adopt batch extraction internally only if per-record failures (#245) preserve indexed errors. Keep collection validation in Pydantic.
- Replace bounded search with native optional matching (#240) only after comparing it with the baseline and explicit alternatives.

Both optimizations require a measured benefit and equivalence tests covering captures, row indices, errors, strictness, validation context, fallback order and resource limits.

## 0.9.0 — Rehearse the stable release

**Required**

- Audit public imports, the parser extension hook, extraction semantics, error codes and input and output schemas. Resolve remaining breaking changes and document migration from 0.4.0.
- Run the core suite across supported Python versions with minimum and current Pydantic and formatparse releases. Run the same consumer examples against the installed wheel on Linux and Windows.
- Keep the optional macOS smoke test available.

**Conditional** — Run the macOS smoke test when a runner is available. Runner availability does not block the release.

## 1.0.0 — Publish the stability contract

**Required**

- Publish the supported pattern behavior, Python and dependency versions, public API and deprecation policy. Spell out which extraction rules, error codes, locations and schema behaviors applications can rely on.
- Run the 0.9.0 consumer examples unchanged against the final wheel. Verify the source distribution passes its suite, the published API matches the tested signatures and no release-blocking regressions remain.

**Conditional** — None. The stability contract covers the features shipped in Stringent. Outstanding upstream proposals can be considered for later releases.

## How we choose work

formatparse matches patterns and extracts captures. Stringent turns those captures into model inputs, selects parsers and reports extraction failures. Pydantic handles coercion, domain rules and serialization. Applications own I/O, scheduling and telemetry.

Prefer an example or a custom parser when it solves a use case without another public interface. Keep search, converter registries, validation pipelines and round-trip formatting outside Stringent.

See the [review of all 30 original proposals](FUTURE_FEATURES.md) for the decisions behind this plan.
