"""Pair each supported Pydantic minor's latest compatible patch with a CI Python."""

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import NotRequired, TypedDict

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import (
    InvalidSdistFilename,
    InvalidWheelFilename,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import Version

File = TypedDict(
    "File",
    {
        "filename": str,
        "yanked": NotRequired[bool | str],
        "requires-python": NotRequired[str | None],
    },
)


def available_pythons() -> list[str]:
    """Use exact CPython patches available from the same uv version as the CI jobs."""
    downloads = subprocess.check_output(
        ["uv", "python", "list", "--only-downloads", "--output-format", "json"]
    )
    return [
        item["version"]
        for item in json.loads(downloads)
        if item["implementation"] == "cpython" and item["variant"] == "default"
    ]


def versions(files: list[File], pythons: list[str]) -> list[dict[str, str]]:
    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    dependencies = map(Requirement, project["dependencies"])
    supported = next(dep.specifier for dep in dependencies if dep.name == "pydantic")
    requires_python = SpecifierSet(project["requires-python"])
    candidates = sorted(
        py
        for py in map(Version, pythons)
        if not py.is_prerelease
        and py in requires_python
        and f"Programming Language :: Python :: {py.major}.{py.minor}" in project["classifiers"]
    )
    latest: dict[tuple[int, int], tuple[Version, Version]] = {}
    for file in files:
        # A yanked file can carry an empty reason string.
        if file.get("yanked", False) is not False:
            continue
        name = file["filename"]
        try:
            if name.endswith(".whl"):
                version = parse_wheel_filename(name)[1]
            elif name.endswith((".tar.gz", ".zip")):
                version = parse_sdist_filename(name)[1]
            else:
                continue
        except (InvalidWheelFilename, InvalidSdistFilename):
            # PyPI still lists historical files with invalid names.
            continue
        if version.is_prerelease or version not in supported:
            continue
        compatible = SpecifierSet(file.get("requires-python") or "")
        python = next((py for py in candidates if py in compatible), None)
        if python is None:
            continue

        # Prefer the latest patch, then the oldest compatible Python across its files.
        line = version.major, version.minor
        previous = latest.get(line)
        if (
            previous is None
            or version > previous[0]
            or (version == previous[0] and python < previous[1])
        ):
            latest[line] = version, python

    if not latest:
        raise ValueError(f"No stable Pydantic versions match {supported} on supported Python")
    return [
        {"version": str(version), "python": str(python)}
        for version, python in sorted(latest.values())
    ]


if __name__ == "__main__":
    print(json.dumps(versions(json.load(sys.stdin)["files"], available_pythons())))
