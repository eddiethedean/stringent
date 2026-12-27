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

## Continuous integration

The [CI workflow](.github/workflows/ci.yml) tests Python 3.11–3.14 on Linux and 3.14 on Windows. To include macOS, select **Also test Python 3.14 on macOS** when running CI manually or use `gh workflow run ci.yml -f macos=true`. The package build runs independently of macOS runner availability. The Linux 3.11 job requires 95% statement coverage. Reproduce it with `uv run --no-sync pytest tests --cov=stringent --cov-report=term-missing --cov-fail-under=95`. Separate jobs check minimum dependencies, code quality, benchmarks and documentation before building and testing the distributions.

Run `actionlint` from the repository root after workflow edits. Pin external actions to full commit hashes and keep their release tags in comments for Dependabot. The release workflow calls the same CI workflow and publishes the distributions it tested.

## Performance

Run `uv run --no-sync pytest benchmarks --benchmark-save=baseline` before a change and `uv run --no-sync pytest benchmarks --benchmark-compare` afterwards on the same machine. CI stores JSON measurements with each run. The regression suite also checks pruning, compilation counts and memory use without imposing timing thresholds on shared runners.

## Packaging and release

Build from the locked environment with `uv build --python .venv/bin/python --no-build-isolation` and check the artifacts with `uv run --no-sync twine check --strict dist/*`. The project version lives in `pyproject.toml`. Update the changelog and lockfile together with it.

Before publishing, configure the PyPI trusted publisher for the GitHub repository, workflow `release.yml` and environment `pypi`. Configure any desired release approvals on that environment. Pushing a matching version tag such as `v0.4.0` triggers checks, publishes the tested distributions, and creates the GitHub release. A tag mismatch stops the workflow before publication.
