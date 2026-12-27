import ast
import subprocess
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Annotated

import pytest
from markdown_it import MarkdownIt
from pydantic import BaseModel, TypeAdapter, ValidationError

from scripts.check_links import DOCS, REPO, check, check_site, destinations
from scripts.examples import PAGES, ROOT, examples, run
from scripts.reference import render
from stringent import (
    Format,
    Json,
    ParseConversionError,
    ParseLimitError,
    ParseMismatch,
    Parser,
)

DOC_PAGES = [page for page in PAGES if page != ROOT / "README.md"]


@pytest.mark.parametrize("page", PAGES, ids=[str(p.relative_to(ROOT)) for p in PAGES])
def test_documented_examples(page: Path) -> None:
    blocks = examples(page)
    if blocks:
        assert len(run(page)) == len(blocks)
        assert not blocks[0].continuation
        assert len(run(page, standalone=True)) == sum(not b.continuation for b in blocks)


def test_readme_examples_and_typing() -> None:
    page = ROOT / "README.md"
    blocks = examples(page)
    assert len(blocks) >= 4
    assert all(block.expected or "assert " in block.code for block in blocks)
    code = "\n\n".join(block.code for block in blocks)
    subprocess.run([sys.executable, "-m", "mypy", "--strict", "-c", code], check=True)


@pytest.mark.parametrize(
    ("path", "heading"),
    [("README.md", "Why Stringent?"), ("docs/index.md", "Why use Stringent with Pydantic?")],
)
def test_validator_comparison(path: str, heading: str) -> None:
    section = (ROOT / path).read_text().split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
    for term in ("Annotated", "BeforeValidator", "ParseMismatch", "ValidationError"):
        assert term in section
    assert "schema" in section.lower()


def test_regex_comparison_includes_padded_input() -> None:
    # The page runner executes both sides of the comparison, including the failure.
    blocks = examples(ROOT / "docs/regex-parsing.md")
    assert any(
        '" AB-007 "' in block.code
        and "string_pattern_mismatch" in block.code
        and "part_adapter.validate_python" in block.code
        for block in blocks
    )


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
        DOCS + "user-guides/best-practices/",
        DOCS + "user-guides/quick-reference/",
        DOCS + "user-guides/troubleshooting/",
        DOCS + "format-syntax/",
        DOCS + "chaining/",
        DOCS + "error-handling/#failure-matrix",
        REPO + "CHANGELOG.md",
        REPO + "ROADMAP.md",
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
        " == Annotated[Member, member_pattern]",
        " == list[ParsedMember]",
    ]
    for expression, check_result in zip(expressions, checks, strict=True):
        exec(f"assert ({expression}){check_result}", namespace)


def test_docs_typing(tmp_path: Path) -> None:
    for page in DOC_PAGES:
        if blocks := examples(page):
            module = "_".join(page.relative_to(ROOT).with_suffix("").parts).replace("-", "_")
            (tmp_path / f"{module}.py").write_text("\n\n".join(b.code for b in blocks))
    subprocess.run([sys.executable, "-m", "mypy", "--strict", str(tmp_path)], check=True)


def test_unmarked_continuation_fails_in_isolation(tmp_path: Path) -> None:
    page = tmp_path / "example.md"
    page.write_text("```python\nx = 42\n```\n\n```python\nassert x == 42\n```")
    assert len(run(page)) == 2
    with pytest.raises(AssertionError, match="not defined"):
        run(page, standalone=True)


def test_public_signatures_use_constructor_inputs() -> None:
    reference = render()
    assert "Format(pattern: str)" in reference
    assert "## `Parser`" in reference
    assert "Format(pattern: str)" in reference
    assert "Regex(pattern: str)" in reference
    assert reference.count("### `_parse(self, value: str)") == 1
    assert reference.count("### `parse(self, value: str)") == 1
    for internal in ("~T", "stringent.", "PlainSerializer"):
        assert internal not in reference


def test_docs_navigation_and_onboarding() -> None:
    config = tomllib.loads((ROOT / "zensical.toml").read_text())["project"]
    assert config["site_url"] == DOCS
    sections = {name: pages for item in config["nav"] for name, pages in item.items()}
    assert list(sections) == ["Getting Started", "Guides", "Reference", "Resources"]
    paths = [
        next(iter(item.values())) if isinstance(item, dict) else item
        for pages in sections.values()
        for item in pages
    ]
    assert paths[:2] == ["index.md", "getting-started.md"]
    assert sorted(paths) == sorted(p.relative_to(ROOT / "docs").as_posix() for p in DOC_PAGES)
    for path in paths[:2]:
        page = ROOT / "docs" / path
        first = examples(page)[0]
        assert "Annotated" in first.code and first.expected
        assert "TypeAdapter" in first.code
    assert "pip install fastapi stringent" not in (ROOT / "docs/fastapi-integration.md").read_text()


def test_rendered_links_and_canonicals(tmp_path: Path) -> None:
    base = DOCS.replace("latest", "v0.4.0")
    (tmp_path / "docs").mkdir()
    for slug in ("index", "guide"):
        (tmp_path / f"docs/{slug}.md").touch()
    guide = tmp_path / "site/guide/index.html"
    guide.parent.mkdir(parents=True)
    home = tmp_path / "site/index.html"
    home.write_text(f'<link rel="canonical" href="{base}"><a href="guide/#model">Start</a>')
    guide.write_text('<link rel="canonical" href="https://py-stringent.readthedocs.io/guide/">')
    with pytest.raises(ValueError, match="canonical"):
        check_site(tmp_path, base)
    canonical = f'<link rel="canonical" href="{base}guide/">'
    guide.write_text(canonical)
    with pytest.raises(ValueError, match="guide/#model"):
        check_site(tmp_path, base)
    guide.write_text(canonical + '<h2 id="model">Model</h2>')
    check_site(tmp_path, base)


def test_format_syntax_reference() -> None:
    markdown = (ROOT / "docs/format-syntax.md").read_text()
    table = markdown.split("## Typed captures")[1].split("```python")[0]
    cells = iter(
        [child.content for child in token.children or () if child.type == "code_inline"]
        for token in MarkdownIt().enable("table").parse(table)
        if token.type == "inline" and token.level > 1
    )
    tested = set()
    for specs, inputs, values in zip(cells, cells, cells, strict=True):
        for spec, text, value in zip(specs, inputs, values, strict=True):
            actual = Format("{field:" + spec + "}").parse(text)["field"]
            expected = (
                datetime.fromisoformat(text) if value == "datetime" else ast.literal_eval(value)
            )
            assert actual == expected and type(actual) is type(expected)
            tested.add(spec)
    assert {"d", "n", "b", "o", "x", "f", "g", "e", "%", "w", "ti"} <= tested

    with pytest.raises(ParseMismatch):
        Format("{name} | {age?:d}").parse("Ada")
    assert Format("{name} | {age?}").parse("Ada") == {"name": "Ada"}


def test_release_installation_and_interface_guidance() -> None:
    for path in ("README.md", "docs/index.md", "docs/getting-started.md"):
        text = (ROOT / path).read_text()
        assert "\npython -m pip install stringent\n" in text
        assert "git+" not in text and "preview" not in text.lower()
        if path != "docs/index.md":
            assert "## Choose an interface" in text
            assert "model_validate_json" in text and "TypeAdapter" in text
    assert "## 0.4.0 — Unreleased" not in (ROOT / "CHANGELOG.md").read_text()


@pytest.mark.parametrize(
    ("parser", "text", "exception", "code"),
    [
        (Format("{age} years"), "unknown", ParseMismatch, "parse_mismatch"),
        (Format("{age}"), "unknown", ValidationError, "int_parsing"),
        (Format("{age:ti}"), "2024-02-31", ParseConversionError, "parse_conversion"),
        (Json(), "[]", ParseMismatch, "parse_mismatch"),
        (Json(), "{broken", ParseMismatch, "parse_mismatch"),
        (Json(), '{"n":' + "9" * 5000 + "}", ParseConversionError, "parse_conversion"),
        (Json(), "[" * 250 + "]" * 250, ParseLimitError, "ParseLimitError"),
        (
            Format("{id}" + "".join(f":{i}={{x{i}?}}" for i in range(14)) + "|{last}!"),
            "A" + "".join(f":{i}=a" for i in range(14)) + "|Z",
            ParseLimitError,
            "ParseLimitError",
        ),
    ],
)
def test_documented_failure_matrix(
    parser: Parser, text: str, exception: type[Exception], code: str
) -> None:
    pattern = parser

    class Record(BaseModel):
        age: int

    record_adapter = TypeAdapter(Annotated[Record, pattern])

    if exception is ValidationError:
        assert parser.parse(text) == {"age": text}
    else:
        with pytest.raises(exception):
            parser.parse(text)
    if exception is ParseLimitError:
        with pytest.raises(ParseLimitError):
            record_adapter.validate_python(text)
    else:
        with pytest.raises(ValidationError) as caught:
            record_adapter.validate_python(text)
        assert caught.value.errors()[0]["type"] == code
    matrix = (ROOT / "docs/error-handling.md").read_text().split("## Validation errors")[0]
    assert any(code in line and exception.__name__ in line for line in matrix.splitlines())


def test_documented_delimiter_pitfalls() -> None:
    assert Format("{name}, {age?}").parse("Ada,31") == {"name": "Ada,31"}
    for value in ("Ada,31", "Ada, 31"):
        assert Format("{name},{age?}").parse(value) == {"name": "Ada", "age": "31"}
    assert Format("{name}, {age}").parse('"Doe, Jane", 31')["name"] != "Doe, Jane"


def test_documented_http_and_example_outputs() -> None:
    for name in ("basic-usage", "chaining", "format-syntax", "user-guides/migration-guide"):
        assert any(block.expected for block in examples(ROOT / f"docs/{name}.md"))
    outputs = [block.expected for block in examples(ROOT / "docs/fastapi-integration.md")]
    assert any(output and output.startswith("200 ") for output in outputs)
    assert "422 ['body', 'members', 0, 'age'] int_parsing\n" in outputs


@pytest.mark.parametrize("page", PAGES, ids=[str(p.relative_to(ROOT)) for p in PAGES])
def test_docs_teach_only_current_api(page: Path) -> None:
    text = page.read_text()
    for retired in (
        "try_parse",
        "try_validate",
        "ParseResult",
        "ParseError",
        ".partial",
        ".unwrap()",
        "parse_with_recovery",
        "model_validate_with_recovery",
        "ParsePattern",
        "JsonParsableModel",
        "ParsableModel",
        "_model_parse_pattern",
        "Chain(",
        "parser=",
        "`Pattern`",
        "stringent.parser",
    ):
        assert retired not in text


def test_fastapi_union_error_locations() -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from tests.sample_models import Owner

    app = FastAPI()

    @app.post("/owners")
    def create(owner: Owner) -> Owner:
        return owner

    response = TestClient(app).post("/owners", json={"pet": "cat=bad"})
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [
        ["body", "pet", "Cat", "age"],
        ["body", "pet", "Dog"],
    ]


def test_json_guidance_and_package_positioning() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert "String pattern parsing for Pydantic" in metadata["description"]
    assert "pydantic>=2.14.4" in metadata["dependencies"]
    for relative in ("README.md", "docs/index.md", "docs/getting-started.md"):
        assert "Pydantic 2.14.4 or later" in (ROOT / relative).read_text()
    for relative in ("README.md", "docs/index.md", "ROADMAP.md"):
        assert "String pattern parsing for Pydantic." in (ROOT / relative).read_text()
    readme = (ROOT / "README.md").read_text()
    assert readme.index("Format(first)") < readme.index("Json()")
    assert DOCS + "json-parsing/" in destinations(readme)
    code = "\n".join(block.code for block in examples(ROOT / "docs/json-parsing.md"))
    for expression in ("model_validate_json(", "pydantic.Json[", "Json() | Format(", "strict=True"):
        assert expression in code


def test_markdown_fences_preserve_locations_and_page_state(tmp_path: Path) -> None:
    page = tmp_path / "fences.md"
    page.write_text("""````markdown
```python
raise RuntimeError
```
````

~~~python
value = 7
~~~

**Continue with the value above.**

````python
print(value)
````

**Output:**

~~~
7
~~~
""")
    assert run(page) == [{"line": 7, "stdout": ""}, {"line": 13, "stdout": "7"}]
    assert run(page, standalone=True) == [{"line": 7, "stdout": ""}]
    assert examples(page)[1].expected == "7\n"


@pytest.mark.parametrize("invalid", ["missing", "```python\npass\n```"])
def test_documented_output_needs_a_plain_fence(tmp_path: Path, invalid: str) -> None:
    page = tmp_path / "output.md"
    page.write_text(f"~~~python\nprint(1)\n~~~\n\n**Output:**\n\n{invalid}")
    with pytest.raises(AssertionError, match=r"output\.md:1: expected"):
        run(page)
