"""Verify that focused regression tests detect known faults in a temporary checkout."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


class Mutation(NamedTuple):
    module: str
    original: str
    replacement: str
    selector: str


MUTATIONS = (
    Mutation(
        "json",
        "allow_inf_nan=False",
        "allow_inf_nan=True",
        "tests/test_json.py::test_json_constants_are_mismatches",
    ),
    Mutation(
        "json",
        'reason == "recursion limit exceeded"',
        "False",
        "tests/test_limits.py::test_json_conversion_and_limit_errors_stop_fallback",
    ),
    Mutation(
        "_pydantic",
        "if same_input(target):",
        "if False:",
        "tests/test_boundaries.py::test_json_text_scores_all_captured_union_fields",
    ),
    Mutation(
        "_pydantic",
        "if _json_value(value):",
        "if True:",
        "tests/test_boundaries.py::test_json_outer_validator_preserves_native_payload_and_model_identity",
    ),
    Mutation(
        "_pydantic",
        "if same_input(target):",
        "if True:",
        "tests/test_schema.py::test_strict_dates_follow_input_origin",
    ),
    Mutation(
        "regex", "k: v.strip()", "k: v", "tests/test_regex.py::test_regex_captures_match_fullmatch"
    ),
    Mutation(
        "regex",
        "if v is not None",
        "if v",
        "tests/test_regex.py::test_regex_captures_match_fullmatch",
    ),
    Mutation(
        "format",
        "return parsed",
        "return {k: v for k, v in parsed.items() if not isinstance(v, str) or v.isascii()}",
        "tests/test_format.py::test_unicode_and_whitespace",
    ),
    Mutation(
        "format",
        "return parsed",
        "return {k: v for k, v in parsed.items() if v != ''}",
        "tests/test_format.py::test_unicode_and_whitespace",
    ),
    Mutation("_optional", "steps > 32768", "False", "tests/test_limits.py::test_step_limit"),
    Mutation(
        "_optional", "attempts > 256", "attempts > 32", "tests/test_limits.py::test_layout_limit"
    ),
    Mutation(
        "_cache", "maxsize=256", "maxsize=None", "tests/test_cache.py::test_independent_lru_bounds"
    ),
    Mutation(
        "json",
        "if not isinstance(data, dict):",
        "if isinstance(data, list):\n            raise ParseConversionError('array')\n"
        "        if not isinstance(data, dict):",
        "tests/test_json.py::test_json_non_objects_can_fall_back",
    ),
    Mutation(
        "json",
        "return data",
        "return data or {'empty': True}",
        "tests/test_json.py::test_json_object_round_trip",
    ),
    Mutation(
        "_pydantic",
        '"parse_mismatch"',
        '"parse_conversion"',
        "tests/test_unions.py::test_union_locations_are_stable",
    ),
    Mutation(
        "_pydantic",
        '"parse_conversion"',
        '"parse_mismatch"',
        "tests/test_chaining.py::test_backend_conversion_errors_stop_fallback",
    ),
)


def run_tests(work: Path, tests: list[str], *, expect_failure: bool = False) -> bool:
    """Distinguish assertion failures from collection, setup and runner errors."""
    report = work / "results.xml"
    report.unlink(missing_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--tb=short",
            "--hypothesis-seed=400",
            f"--junitxml={report}",
            *tests,
        ],
        cwd=work,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=60,
    )
    if result.returncode not in (0, 1) or not report.exists():
        raise SystemExit(result.stdout)
    root = ElementTree.parse(report)
    failed = root.find(".//failure") is not None
    if (
        root.find(".//error") is not None
        or root.find(".//skipped") is not None
        or failed != bool(result.returncode)
    ):
        raise SystemExit(result.stdout)
    if failed and not expect_failure:
        raise SystemExit(result.stdout)
    return failed


def main() -> None:
    with TemporaryDirectory() as directory:
        work = Path(directory)
        for folder in ("stringent", "tests"):
            shutil.copytree(
                ROOT / folder, work / folder, ignore=shutil.ignore_patterns("__pycache__")
            )
        shutil.copy(ROOT / "pyproject.toml", work)
        run_tests(work, sorted({mutation.selector for mutation in MUTATIONS}))
        for mutation in MUTATIONS:
            path = work / "stringent" / f"{mutation.module}.py"
            source = path.read_text(encoding="utf-8")
            if source.count(mutation.original) != 1:
                raise SystemExit(f"Expected one match for {mutation.original!r} in {path.name}")
            changed = source.replace(mutation.original, mutation.replacement)
            compile(changed, str(path), "exec")
            path.write_text(changed, encoding="utf-8")
            if not run_tests(work, [mutation.selector], expect_failure=True):
                raise SystemExit(f"Surviving mutation: {mutation}")
            path.write_text(source, encoding="utf-8")
            print(f"Detected {path.name} change to {mutation.replacement!r}")


if __name__ == "__main__":
    main()
