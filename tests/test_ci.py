"""The release checks must fail when a coverage or mutation requirement is missed."""

from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import pytest

from scripts.check_coverage import check
from scripts.check_mutations import run_tests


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
