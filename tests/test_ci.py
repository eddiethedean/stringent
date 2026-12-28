"""The release checks must fail when a coverage or mutation requirement is missed."""

from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import pytest

from scripts.check_coverage import check
from scripts.check_mutations import run_tests
from scripts.pydantic_matrix import File, versions


@pytest.mark.parametrize(("lines", "branches"), [(95, 95), (94, 100), (100, 94), (100, 0)])
def test_coverage_thresholds(tmp_path: Path, lines: int, branches: int) -> None:
    report = tmp_path / "coverage.xml"
    report.write_text(
        f'<coverage lines-covered="{lines}" lines-valid="100" '
        f'branches-covered="{branches}" branches-valid="{100 if branches else 0}"/>'
    )
    if lines == branches == 95:
        check(report)
    else:
        with pytest.raises(SystemExit, match="95%"):
            check(report)


@pytest.mark.parametrize(
    ("status", "element"), [(1, "error"), (0, "skipped"), (2, "failure"), (1, "failure")]
)
def test_mutations_require_test_failures(tmp_path: Path, status: int, element: str) -> None:
    def run(*args: object, **kwargs: object) -> CompletedProcess[str]:
        (tmp_path / "results.xml").write_text(
            f"<testsuite><testcase><{element}/></testcase></testsuite>"
        )
        return CompletedProcess(["pytest"], status, stdout="pytest output")

    with patch("scripts.check_mutations.subprocess.run", side_effect=run):
        if status == 1 and element == "failure":
            assert run_tests(tmp_path, ["test_case"], expect_failure=True)
        else:
            with pytest.raises(SystemExit, match="pytest output"):
                run_tests(tmp_path, ["test_case"], expect_failure=True)


def test_pydantic_matrix_tracks_supported_minors() -> None:
    files: list[File] = [
        {"filename": f"pydantic-{version}.tar.gz", "yanked": False}
        for version in ("2.14.3", "2.14.4", "2.15.10", "2.15.9", "2.16.0rc1", "2.17.0.dev1")
    ]
    with pytest.raises(ValueError, match="No stable Pydantic"):
        versions(files[:1], ["3.11.15"])

    files.extend(
        [
            {"filename": "pydantic-0.18-py36+-none-any.whl", "yanked": False},
            {"filename": "pydantic-2.15.10-py3-none-any.whl", "yanked": False},
            {"filename": "pydantic-2.15.11.tar.gz", "yanked": ""},
            {"filename": "pydantic-2.16.0.tar.gz", "yanked": True},
            {"filename": "pydantic-2.16.0-py3-none-any.whl", "yanked": False},
        ]
    )
    assert versions(files[::-1], ["3.11.15"]) == [
        {"version": version, "python": "3.11.15"} for version in ("2.14.4", "2.15.10", "2.16.0")
    ]


@pytest.mark.parametrize("suffix", ["tar.gz", "zip"])
def test_invalid_sdist_does_not_hide_unyanked_release(suffix: str) -> None:
    files: list[File] = [
        {"filename": f"pydantic-0.legacy.{suffix}", "yanked": False},
        {"filename": "pydantic-2.14.4.tar.gz", "requires-python": None},
    ]
    assert versions(files, ["3.11.15"]) == [{"version": "2.14.4", "python": "3.11.15"}]


def test_pydantic_matrix_pairs_each_minor_with_compatible_python() -> None:
    files: list[File] = [
        {"filename": "pydantic-2.14.4.tar.gz"},
        {"filename": "pydantic-2.14.5.tar.gz", "requires-python": ">=3.12"},
        {"filename": "pydantic-2.14.6.tar.gz", "requires-python": ">=3.15"},
        {"filename": "pydantic-2.15.0.tar.gz", "requires-python": ">=3.11.1,<3.12"},
        {"filename": "pydantic-2.16.0.tar.gz", "requires-python": ">=3.13"},
        {"filename": "pydantic-2.16.0-py3-none-any.whl", "requires-python": ">=3.12"},
    ]
    pythons = ["3.15.0", "3.13.12", "3.12.13", "3.11.15", "3.10.20"]
    expected = [
        {"version": "2.14.5", "python": "3.12.13"},
        {"version": "2.15.0", "python": "3.11.15"},
        {"version": "2.16.0", "python": "3.12.13"},
    ]
    assert versions(files, pythons) == versions(files[::-1], pythons) == expected
    with pytest.raises(ValueError, match="No stable Pydantic"):
        versions(files, ["3.10.20"])
