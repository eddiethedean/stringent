# Review of the original 30 proposals

Stringent provides string pattern parsing for Pydantic. The [roadmap](ROADMAP.md) sets the direction from 0.5.0 to 1.0.0. This page records the decisions made against the [0.4.0 implementation](CHANGELOG.md).

The numbers link to the original GitHub proposals. Their code sketches predate the current interface. Use the [API reference](docs/api-reference.md) for working syntax.

## Open proposals with a narrower scope

| Issue | Proposal | Decision |
| --- | --- | --- |
| [#4](https://github.com/eddiethedean/stringent/issues/4) | Better error messages | 0.5.0 will identify likely capture and alias mistakes. Suggest a correction only when the model provides enough evidence. |
| [#5](https://github.com/eddiethedean/stringent/issues/5) | Pattern debugging | 0.6.0 will explain the result of each attempted alternative in a chain. Keep this tied to the actual validation call. |
| [#10](https://github.com/eddiethedean/stringent/issues/10) | Performance optimization | 0.8.0 will profile mixed batches before changing the existing [compilation caches](stringent/_cache.py). Parallel scheduling belongs to the caller. |
| [#20](https://github.com/eddiethedean/stringent/issues/20) | Benchmark tooling | 0.8.0 will make historical comparisons reproducible using the existing [benchmark suite](benchmarks/test_parsing.py). Keep benchmarking dependencies in development. |
| [#23](https://github.com/eddiethedean/stringent/issues/23) | Cookbook | 0.7.0 will organize complete, tested recipes by task, including invalid inputs and Pydantic errors. |

## Completed by 0.4.0

| Issue | Proposal | Decision |
| --- | --- | --- |
| [#3](https://github.com/eddiethedean/stringent/issues/3) | Definition-time pattern validation | [Construction checks](tests/test_parser_contract.py) reject invalid format and regex syntax before validation. Comparing captures with model fields is separate work for 0.5.0. |
| [#9](https://github.com/eddiethedean/stringent/issues/9) | Composition and reuse | [Parser chains](docs/chaining.md) implement the issue’s `\|` example and preserve order. Joining fragments into a single pattern is a different operation and stays in Python. |
| [#16](https://github.com/eddiethedean/stringent/issues/16) | Post-parse validation | Pydantic [field validators](docs/user-guides/best-practices.md) and [model validators](tests/test_validation.py) run on extracted data. The requested behavior uses native hooks without a second registration API. |
| [#21](https://github.com/eddiethedean/stringent/issues/21) | Comprehensive examples | [Executable examples](tests/test_documentation.py) cover requests, logs and structured fields. The guides include [migration](docs/user-guides/migration-guide.md) and [best practices](docs/user-guides/best-practices.md). |
| [#25](https://github.com/eddiethedean/stringent/issues/25) | CI and release checks | [CI](https://github.com/eddiethedean/stringent/blob/main/.github/workflows/ci.yml) reports coverage, runs [resource regression tests](tests/test_limits.py) and saves automated benchmark results. Historical timing comparisons and native wheel checks remain separate follow-ups. |

## Retired as not planned

| Issue | Proposal | Decision |
| --- | --- | --- |
| [#1](https://github.com/eddiethedean/stringent/issues/1) | Round-trip serialization | Trimming, omitted values and type coercion lose information. Keep the source text if exact reproduction matters, or use Pydantic serializers for output. |
| [#2](https://github.com/eddiethedean/stringent/issues/2) | Custom converters | Use Pydantic field validators for date, enum and number conversions. A converter registry would duplicate those rules. |
| [#6](https://github.com/eddiethedean/stringent/issues/6) | More built-in formats | Use a [custom parser](docs/advanced-patterns.md#custom-parsers) for XML, YAML or TOML. Each decoder brings its own dependency and input policies. |
| [#7](https://github.com/eddiethedean/stringent/issues/7) | Pattern templates | Python functions can build reusable parser instances. A template language would introduce another substitution syntax. |
| [#8](https://github.com/eddiethedean/stringent/issues/8) | Conditional matching | Use ordered alternatives for ordinary fallback. A custom parser can check a prefix and raise `ParseMismatch`. |
| [#11](https://github.com/eddiethedean/stringent/issues/11) | Async parsing | A single validation call processes data already in memory. Await network or file reads in the application. |
| [#12](https://github.com/eddiethedean/stringent/issues/12) | Streaming parser | Iterate over records and validate each as it arrives. The 0.7.0 cookbook will show how to catch validation errors per row. |
| [#13](https://github.com/eddiethedean/stringent/issues/13) | Pattern versioning | Applications choose their supported input versions. Use explicit alternatives or distinct model types for different layouts. |
| [#14](https://github.com/eddiethedean/stringent/issues/14) | Metrics and analytics | Applications decide what to measure, retain and report. Keep telemetry outside the validation call. |
| [#15](https://github.com/eddiethedean/stringent/issues/15) | Delimiter options | [Format literals](docs/format-syntax.md), alternatives and character classes already express separators. Quoted CSV needs a CSV reader. |
| [#17](https://github.com/eddiethedean/stringent/issues/17) | Pattern testing framework | Direct extraction and validation work with ordinary pytest assertions. A custom test base class adds no parsing capability. |
| [#18](https://github.com/eddiethedean/stringent/issues/18) | IDE tools and stubs | Inline types, `py.typed` and [consumer type checks](tests/test_typing.py) cover Python typing. Editor-specific placeholder completion and refactoring are outside the library. |
| [#19](https://github.com/eddiethedean/stringent/issues/19) | Pattern documentation generator | Use Pydantic schemas and explicit examples. Dynamic parsers cannot reliably describe their accepted text from a definition alone. |
| [#22](https://github.com/eddiethedean/stringent/issues/22) | Interactive tutorial | Maintain one set of runnable Markdown examples. A separate notebook tutorial would duplicate setup and testing. |
| [#24](https://github.com/eddiethedean/stringent/issues/24) | Migration tooling | Use the [migration guide](docs/user-guides/migration-guide.md). Automatic conversion cannot infer validation intent, and compatibility helpers would restore retired interfaces. |
| [#26](https://github.com/eddiethedean/stringent/issues/26) | Pre-commit hooks | [Contributor commands](CONTRIBUTING.md) reproduce CI locally. Leave hook installation to individual contributors. |
| [#27](https://github.com/eddiethedean/stringent/issues/27) | Docker support | The locked Python environment already covers development and CI. The library has no service to deploy. |
| [#28](https://github.com/eddiethedean/stringent/issues/28) | Machine-learned patterns | A few examples cannot establish the intended grammar. Keep input formats explicit and reviewable. |
| [#29](https://github.com/eddiethedean/stringent/issues/29) | Automatic pattern rewriting | Changing a pattern can change captures and fallback behavior. Optimize measured implementation costs while preserving the declared grammar. |
| [#30](https://github.com/eddiethedean/stringent/issues/30) | Cross-language patterns | The contract depends on Python annotations, Pydantic models and Python regex behavior. A portable pattern specification would be a separate project. |
