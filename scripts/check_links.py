"""Check README links and badge images offline, including published docs targets."""

from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote, urlsplit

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


if __name__ == "__main__":
    check((ROOT / "README.md").read_text(), built=True)
