import subprocess
import sys
from pathlib import Path

import pytest
from markdown_it import MarkdownIt

from scripts.check_links import DOCS, REPO, check, destinations
from scripts.examples import PAGES, ROOT, examples, run

DOC_PAGES = [page for page in PAGES if page != ROOT / "README.md"]


@pytest.mark.parametrize("page", DOC_PAGES, ids=[str(p.relative_to(ROOT)) for p in DOC_PAGES])
def test_documented_examples(page: Path) -> None:
    if examples(page):
        assert run(page)


def test_readme_examples_and_typing() -> None:
    page = ROOT / "README.md"
    blocks = examples(page)
    assert len(blocks) >= 4
    assert all(block.expected or "assert " in block.code for block in blocks)
    assert len(run(page)) == len(blocks)
    code = "\n\n".join(block.code for block in blocks)
    subprocess.run([sys.executable, "-m", "mypy", "--strict", "-c", code], check=True)


def test_example_contracts(tmp_path: Path) -> None:
    page = tmp_path / "sample.md"
    page.write_text("""```python
x = 42
```
```python
# example: isolated
assert 'x' not in globals()
```
```python
# example: skip illustration
raise RuntimeError
```
```python
print(x)
```

**Output:**
```
43
```
""")
    with pytest.raises(AssertionError, match="expected"):
        run(page)
    page.write_text("```python\n# example: raises ValueError\npass\n```")
    with pytest.raises(AssertionError, match="expected ValueError"):
        run(page)


def test_readme_published_links() -> None:
    markdown = (ROOT / "README.md").read_text()
    check(markdown)
    assert {
        DOCS + "user-guides/migration-guide/",
        REPO + "CHANGELOG.md",
        REPO + "CONTRIBUTING.md",
        REPO + "LICENSE",
        REPO + "stringent/py.typed",
        "https://pypi.org/project/stringent/",
    } <= set(destinations(markdown))


@pytest.mark.parametrize(
    "markdown",
    [
        "[guide](docs/guide.md)",
        "[![license](https://example.org/badge.svg)](LICENSE)",
        "![badge](./badge.svg)",
        "[changes][release]\n\n[release]: CHANGELOG.md",
        "[contributing](/CONTRIBUTING.md)",
        "[broken](https://)",
        f"[missing]({REPO}absent.md)",
        f"[missing]({DOCS}absent/)",
    ],
)
def test_readme_rejects_broken_links(markdown: str) -> None:
    with pytest.raises(ValueError, match="README"):
        check(markdown)


def test_generated_readme_anchors(tmp_path: Path) -> None:
    source = tmp_path / "docs" / "usage.md"
    source.parent.mkdir()
    source.write_text("# Usage")
    page = tmp_path / "site" / "usage" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text('<h2 id="examples">Examples</h2>')
    check(f"[examples]({DOCS}usage/#examples)", tmp_path, built=True)
    with pytest.raises(ValueError, match="target"):
        check(f"[examples]({DOCS}usage/#missing)", tmp_path, built=True)


def test_readme_parser_table() -> None:
    """Exercise the rendered code cells, including the escaped chain operator."""
    page = ROOT / "README.md"
    table = page.read_text().split("## Parser reference\n")[1].strip().split("\n\n", 1)[0]
    expressions = [
        child.content
        for token in MarkdownIt().enable("table").parse(table)
        for child in token.children or ()
        if child.type == "code_inline"
    ]
    namespace: dict[str, object] = {}
    for block in examples(page):
        exec(block.code, namespace)
    exec("from stringent import Regex", namespace)
    checks = [
        '.parse("Ada, 31") == {"name": "Ada", "age": "31"}',
        '.parse("Ada, 31")["age"] == 31',
        '.parse("Ada") == {"name": "Ada"}',
        """.parse('{"name":"Ada"}') == {"name":"Ada"}""",
        '.parse("id=42") == {"id":"42"}',
        '.parse("Ada, 31")["name"] == "Ada"',
        " == Annotated[Member, Json()]",
        " == list[ParsedMember]",
    ]
    for expression, check_result in zip(expressions, checks, strict=True):
        exec(f"assert ({expression}){check_result}", namespace)
