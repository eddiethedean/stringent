"""Execute documented Python in page order, with explicit exceptions and output checks."""

import io
import re
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
BLOCK = re.compile(
    r"^```python\n(.*?)^```[ \t]*$(?:\n+\*\*Output:\*\*\n```\n(.*?)^```)?", re.S | re.M
)


@dataclass(frozen=True)
class Example:
    code: str
    line: int
    expected: str | None
    continuation: bool


def examples(page: Path) -> list[Example]:
    content = page.read_text()
    return [
        Example(
            m[1].strip(),
            content.count("\n", 0, m.start()) + 1,
            m[2],
            content[: m.start()].rstrip().split("\n")[-1].startswith("**Continue with "),
        )
        for m in BLOCK.finditer(content)
    ]


def run(page: Path, *, standalone: bool = False) -> list[dict[str, object]]:
    shared: dict[str, object] = {}
    results = []
    for block in examples(page):
        if standalone and block.continuation:
            continue
        code = block.code
        directive = code.splitlines()[0]
        if directive.startswith("# example: skip "):
            continue
        namespace = {} if standalone or directive == "# example: isolated" else shared
        namespace["__name__"] = "__main__"
        expected_error = (
            directive.removeprefix("# example: raises ")
            if directive.startswith("# example: raises ")
            else None
        )
        output = io.StringIO()
        location = f"{page}:{block.line}"
        try:
            with redirect_stdout(output):
                exec(compile(code, location, "exec"), namespace)
        except Exception as exc:
            if type(exc).__name__ != expected_error:
                raise AssertionError(f"{location}: {exc}") from exc
        else:
            if expected_error:
                raise AssertionError(f"{location}: expected {expected_error}")
        actual = output.getvalue().rstrip()
        if block.expected is not None and actual != block.expected.rstrip():
            raise AssertionError(f"{location}: expected {block.expected!r}, got {actual!r}")
        results.append({"line": block.line, "stdout": actual})
    return results


if __name__ == "__main__":
    for page in PAGES:
        print(page.relative_to(ROOT), len(run(page)))
