"""Check local targets and anchors for README links to the generated documentation."""

import re
from pathlib import Path
from urllib.parse import urlsplit


def check() -> None:
    urls = re.findall(
        r"https://py-stringent\.readthedocs\.io/en/latest/([^)]+)\)", Path("README.md").read_text()
    )
    for url in urls:
        target = urlsplit(url)
        page = Path("site") / target.path / "index.html"
        if not page.is_file() or (
            target.fragment and f'id="{target.fragment}"' not in page.read_text()
        ):
            raise SystemExit(f"Invalid README documentation link: {url}")


if __name__ == "__main__":
    check()
