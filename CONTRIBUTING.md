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

The [CI workflow](.github/workflows/ci.yml) tests Python 3.11–3.14 on Linux and 3.14 on Windows. To include macOS, select **Also test Python 3.14 on macOS** when running CI manually or use `gh workflow run ci.yml -f macos=true`. The package build runs independently of macOS runner availability. Separate jobs check minimum dependencies, code quality, benchmarks and documentation before building and testing the distributions.

CI checks the exact Pydantic minimum separately. On every run, it reads the Pydantic requirement from `pyproject.toml` and queries PyPI for the newest stable, non-yanked patch in each matching minor line that supports at least one of our Python versions. Each patch runs the full suite on Linux with the oldest compatible Python line listed in our project classifiers. CI uses the exact CPython patch available from uv to check `Requires-Python`. New minor releases join the matrix on the next CI run without a lockfile update.

To reproduce one entry, substitute both versions from its job name and run these commands from the repository root.

```bash
uv venv --python 3.11.15 .venv-pydantic
uv pip install --python .venv-pydantic/bin/python --group test . 'pydantic==2.14.4'
uv pip check --python .venv-pydantic/bin/python
.venv-pydantic/bin/python -m pytest tests
```

The Linux 3.11 job requires at least 95% statement coverage and 95% branch coverage independently. Run the same coverage and mutation checks locally with the test group installed.

```bash
uv run --no-sync pytest tests --cov=stringent --cov-branch --cov-report=xml --cov-report=term-missing --cov-fail-under=95
uv run --no-sync python -m scripts.check_coverage
uv run --no-sync python -m scripts.check_mutations
```

The mutation check runs focused tests on an unchanged temporary copy, then introduces one known regression at a time. Each regression must make its target test fail. When refactoring a targeted line, update the corresponding source fragment and test selector in [the mutation checks](scripts/check_mutations.py).

For exploratory mutation testing on Linux or macOS, run a module at a time. The configuration skips the documentation and CI tooling tests in the temporary copy.

```bash
uv run --locked --group test --with mutmut==3.10.0 mutmut run --max-children 1 'stringent.regex*'
uv run --locked --group test --with mutmut==3.10.0 mutmut results
```

Inspect survivors for missing assertions. The regex trial exposed missing checks for the original compilation error and the pattern in a mismatch. Keep the targeted CI checks for faults such as returning a fabricated field for an empty JSON object. Generated mutations do not guarantee those specific changes.

Run `actionlint` from the repository root after workflow edits. Pin external actions to full commit hashes and keep their release tags in comments for Dependabot. The release workflow calls the same CI workflow and publishes the distributions it tested.

## Performance

Run `uv run --no-sync pytest benchmarks --benchmark-save=baseline` before a change and `uv run --no-sync pytest benchmarks --benchmark-compare` afterwards on the same machine. CI stores JSON measurements with each run. The regression suite also checks pruning, compilation counts and memory use without imposing timing thresholds on shared runners.

Run `pytest benchmarks/test_integration.py --benchmark-json=integration.json` to compare native validation, extraction and mixed batches. The large mapping cases include a separate `peak_python_bytes` sample of Python allocations in the benchmark metadata. This excludes native decoder allocations.

## Packaging and release

Build from the locked environment with `uv build --python .venv/bin/python --no-build-isolation` and check the artifacts with `uv run --no-sync twine check --strict dist/*`. The project version lives in `pyproject.toml`. Update the changelog and lockfile together with it.

Before publishing, configure the PyPI trusted publisher for the GitHub repository, workflow `release.yml` and environment `pypi`. Configure any desired release approvals on that environment. Pushing a matching version tag such as `v0.4.0` triggers checks, publishes the tested distributions, and creates the GitHub release. A tag mismatch stops the workflow before publication.
