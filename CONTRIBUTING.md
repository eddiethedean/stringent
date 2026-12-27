# Contributing

Use Python 3.11 and uv 0.11.3 to reproduce the release checks. The library supports Python 3.11 and later. Clone the repository and run these commands from its root.

```bash
uv sync --python 3.11 --locked --all-groups
uv run --no-sync pytest tests
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy stringent tests scripts
uv run --no-sync pyright --pythonpath .venv/bin/python
```

The `test`, `lint`, `benchmark` and `docs` groups can also be installed separately. Update `uv.lock` with `uv lock` after changing dependencies. Use a focused regression test for each behavior change. See [documentation development](README_DOCS.md) for example directives and link checks.

## Performance

Run `uv run --no-sync pytest benchmarks --benchmark-save=baseline` before a change and `uv run --no-sync pytest benchmarks --benchmark-compare` afterwards on the same machine. CI stores JSON measurements with each run. The regression suite also checks pruning, compilation counts and memory use without imposing timing thresholds on shared runners.

## Packaging and release

Build from the locked environment with `uv build --python .venv/bin/python --no-build-isolation` and check the artifacts with `uv run --no-sync twine check --strict dist/*`. The project version lives in `pyproject.toml`. Update the changelog and lockfile together with it.

Before publishing, configure the PyPI trusted publisher for the GitHub repository, workflow `release.yml` and environment `pypi`. Configure any desired release approvals on that environment. Pushing a matching version tag such as `v0.4.0` triggers checks, publishes the tested distributions, and creates the GitHub release. A tag mismatch stops the workflow before publication.
