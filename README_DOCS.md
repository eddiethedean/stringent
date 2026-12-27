# Documentation development

Zensical reads [zensical.toml](zensical.toml) and the Markdown pages in `docs/`. Use Python 3.11 for reproducible generated signatures.

```bash
uv sync --locked --python 3.11 --all-groups
uv run --no-sync python -m scripts.reference
uv run --no-sync python -m scripts.examples
uv run --no-sync pytest tests/test_documentation.py
uv run --no-sync zensical build --clean --strict
uv run --no-sync python -m scripts.check_links
uv run --no-sync zensical serve
```

Edit `scripts/api-reference.md` and run `python -m scripts.reference` to refresh the signatures in `docs/api-reference.md`. Commit both files. CI verifies it using `python -m scripts.reference --check`. The [Read the Docs build](.readthedocs.yaml) uses the locked documentation group, sets the canonical URL for the build language and version, then publishes the generated HTML. Local builds use `/en/latest/`. The link checker validates the canonical URL of each generated page and checks internal links and fragments offline.

Keep the PyPI installation command consistent across the README, homepage and getting started guide. Run the documentation tests with the test group installed to exercise FastAPI requests.

## Example conventions

The test suite uses markdown-it-py to discover Python fences in the README and every Markdown page under `docs/`. It accepts backticks and tildes and ignores examples quoted inside longer fences. Blocks on one page share definitions in order. Tests also run each README and documentation block in a fresh namespace unless the paragraph directly above it begins with `**Continue with `. Name the definitions and the section where readers can find them. Keep the first example on each page self-contained. Tests type-check all Python blocks together per page with strict mypy. Put an **Output:** heading followed by a plain fenced block immediately after an example to assert its printed output.

The Sybil 10.2 trial found the same examples. Its default Python runner treated the intentional syntax error in the regex guide as a failure. Keep the page runner for expected errors, output comparisons, fresh namespaces and the installed-wheel check.

Use absolute HTTPS URLs for README links and badge images so they resolve on PyPI. The link checker verifies repository files locally and checks Read the Docs pages and anchors against the generated site. It also compares all rendered code blocks with their source fences in order, including repeated examples and their outputs, and checks for stray backslashes in parser chains. Inside Zensical tables, use `<code>a &#124; b</code>` for a literal pipe. External services are not contacted.

Every Python block in the README should assert a result or include checked output. CI compares the installed wheel description with the README and runs its examples against the installed package.

Use one of these comments on the first line of a block when needed.

- `# example: isolated` runs with fresh definitions.
- `# example: raises ParseMismatch` requires the named exception.
- `# example: skip legacy dependency` skips a deliberately illustrative block in the runner. Published documentation tests require every example to run.

Use `uv run --no-sync python -m scripts.capture_example_outputs` to inspect output as JSON.
