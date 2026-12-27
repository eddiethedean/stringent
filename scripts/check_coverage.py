"""Require statement and branch coverage independently in pytest-cov's XML report."""

from pathlib import Path
from xml.etree import ElementTree


def check(report: Path) -> None:
    root = ElementTree.parse(report).getroot()
    for metric in ("lines", "branches"):
        covered = int(root.attrib[f"{metric}-covered"])
        total = int(root.attrib[f"{metric}-valid"])
        if not total or 100 * covered < 95 * total:
            raise SystemExit(
                f"Expected coverage of at least 95% of {metric}, got {covered}/{total}"
            )
        print(f"{metric}: {covered}/{total} ({covered / total:.2%})")


if __name__ == "__main__":
    check(Path("coverage.xml"))
