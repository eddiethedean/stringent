"""Execute documented Python in page order, with explicit exceptions and output checks."""

import io
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]


@dataclass(frozen=True)
class Example:
    code: str
    line: int
    expected: str | None
    continuation: bool


def examples(page: Path) -> list[Example]:
    tokens = [t for t in MarkdownIt().parse(page.read_text()) if t.type in {"inline", "fence"}]
    blocks = []
    for i, token in enumerate(tokens):
        if token.type != "fence" or token.info.strip() != "python":
            continue
        assert token.map is not None
        continuation = (
            i > 0
            and tokens[i - 1].type == "inline"
            and tokens[i - 1].content.startswith("**Continue with ")
        )
        expected = None
        if (
            i + 1 < len(tokens)
            and tokens[i + 1].type == "inline"
            and tokens[i + 1].content == "**Output:**"
        ):
            if i + 2 >= len(tokens) or tokens[i + 2].type != "fence" or tokens[i + 2].info.strip():
                raise AssertionError(f"{page}:{token.map[0] + 1}: expected a plain output fence")
            expected = tokens[i + 2].content
        blocks.append(Example(token.content.rstrip(), token.map[0] + 1, expected, continuation))
    return blocks


def run(page: Path, *, standalone: bool = False) -> list[dict[str, object]]:
    shared: dict[str, object] = {}
    results = []
    for block in examples(page):
        if standalone and block.continuation:
            continue
        code = block.code
        directive = code.partition("\n")[0]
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
