"""Check README links, built documentation links and canonical URLs offline."""

import os
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/eddiethedean/stringent/blob/main/"
DOCS = "https://py-stringent.readthedocs.io/en/latest/"


def destinations(markdown: str) -> Iterator[str]:
    """Include linked badges and reference links, skipping code samples."""
    for token in MarkdownIt().enable("table").parse(markdown):
        for child in token.children or ():
            if child.type == "link_open":
                yield str(child.attrGet("href") or "")
            elif child.type == "image":
                yield str(child.attrGet("src") or "")


def check(markdown: str, root: Path = ROOT, *, built: bool = False) -> None:
    for url in destinations(markdown):
        target = urlsplit(url)
        if target.scheme != "https" or not target.hostname:
            raise ValueError(f"README requires absolute HTTPS links: {url}")
        if url.startswith(REPO):
            path = unquote(urlsplit(url.removeprefix(REPO)).path)
            if not (root / path).is_file():
                raise ValueError(f"Missing README repository file: {url}")
        if target.hostname == "py-stringent.readthedocs.io":
            if not url.startswith(DOCS):
                raise ValueError(f"Unexpected README documentation URL: {url}")
            slug = unquote(urlsplit(url.removeprefix(DOCS)).path).rstrip("/")
            source = root / "docs" / slug
            if not (
                (source / "index.md").is_file() or (slug and source.with_suffix(".md").is_file())
            ):
                raise ValueError(f"Missing README documentation page: {url}")
            if built:
                page = root / "site" / slug / "index.html"
                if not page.is_file() or (
                    target.fragment and f'id="{unquote(target.fragment)}"' not in page.read_text()
                ):
                    raise ValueError(f"Invalid generated README target: {url}")


class Page(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: set[str] = set()
        self.canonicals: list[str] = []
        self.blocks: list[str] = []
        self.inline: list[str] = []
        self._in_pre = False
        self._parts: list[str] | None = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "pre":
            self._in_pre = True
        if tag == "code":
            self._parts = []
        attributes = dict(attrs)
        if anchor := attributes.get("id"):
            self.ids.add(anchor)
        if href := attributes.get("href"):
            if tag == "a":
                self.links.add(href)
            if tag == "link" and attributes.get("rel") == "canonical":
                self.canonicals.append(href)

    def handle_data(self, data: str) -> None:
        if self._parts is not None:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "code" and self._parts is not None:
            target = self.blocks if self._in_pre else self.inline
            target.append("".join(self._parts).rstrip())
            self._parts = None
        if tag == "pre":
            self._in_pre = False


def check_examples(source: Path, page: Page) -> None:
    """Check the text readers can copy after syntax highlighting and entity decoding."""
    for code in page.inline:
        if r" \| " in code:
            raise ValueError(f"Escaped parser operator on {source}: {code}")

    # Check every fence in order, including shell commands and plain outputs.
    # Inline snippets cannot substitute for a missing example or output.
    fences = [token for token in MarkdownIt().parse(source.read_text()) if token.type == "fence"]
    if len(fences) != len(page.blocks):
        raise ValueError(
            f"Rendered example count differs on {source}: "
            f"expected {len(fences)}, found {len(page.blocks)}"
        )
    for fence, visible in zip(fences, page.blocks, strict=True):
        if fence.content.rstrip() != visible:
            assert fence.map is not None
            raise ValueError(f"Rendered example differs from {source}:{fence.map[0] + 1}")


def check_site(root: Path = ROOT, base: str = DOCS) -> None:
    pages: dict[str, Page] = {}
    for source in (root / "docs").rglob("*.md"):
        path = source.relative_to(root / "docs")
        folder = path.parent if path.name == "index.md" else path.with_suffix("")
        url = urljoin(base, folder.as_posix() + "/")
        page = Page((root / "site" / folder / "index.html").read_text())
        if page.canonicals != [url]:
            raise ValueError(f"Expected canonical {url}, found {page.canonicals}")
        check_examples(source, page)
        pages[url] = page

    for url, page in pages.items():
        for href in page.links:
            target, fragment = urldefrag(urljoin(url, href))
            if urlsplit(target).netloc != urlsplit(base).netloc:
                continue
            if target not in pages or (fragment and unquote(fragment) not in pages[target].ids):
                raise ValueError(f"Broken link on {url}: {href}")


if __name__ == "__main__":
    check((ROOT / "README.md").read_text(), built=True)
    language = os.getenv("READTHEDOCS_LANGUAGE", "en")
    version = os.getenv("READTHEDOCS_VERSION", "latest")
    check_site(base=f"https://py-stringent.readthedocs.io/{language}/{version}/")
