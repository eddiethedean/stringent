# Documentation development

Zensical reads [zensical.toml](zensical.toml) and the Markdown pages in `docs/`. Use Python 3.11 for reproducible generated signatures.

```bash
uv sync --locked --python 3.11 --all-groups
uv run --no-sync python -m scripts.reference
uv run --no-sync python -m scripts.examples
uv run --no-sync zensical build --clean --strict
uv run --no-sync python -m scripts.check_links
uv run --no-sync zensical serve
```

Commit the generated `docs/signatures.md` with public API changes. CI verifies it using `python -m scripts.reference --check`. The [Read the Docs build](.readthedocs.yaml) uses the locked documentation group and publishes the generated HTML.

## Example conventions

The test suite discovers fenced Python examples in the README and every Markdown page under `docs/`. Blocks on one page share definitions in order. Put an **Output:** heading followed by a plain fenced block immediately after an example to assert its printed output.

Use absolute HTTPS URLs for README links and badge images so they resolve on PyPI. The link checker verifies repository files locally and checks Read the Docs pages and anchors against the generated site. External services are not contacted.

Every Python block in the README should assert a result or include checked output. CI compares the installed wheel description with the README and runs its examples against the installed package.

Use one of these comments on the first line of a block when needed.

- `# example: isolated` runs with fresh definitions.
- `# example: raises ParseMismatch` requires the named exception.
- `# example: skip legacy dependency` skips a deliberately illustrative block. Include a reason.

Use `uv run --no-sync python -m scripts.capture_example_outputs` to inspect output as JSON.
