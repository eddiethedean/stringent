import subprocess
import sys
from pathlib import Path

import pytest

from scripts.examples import PAGES, ROOT, examples, run


@pytest.mark.parametrize("page", PAGES, ids=[str(p.relative_to(ROOT)) for p in PAGES])
def test_documented_examples(page: Path) -> None:
    if examples(page):
        assert run(page)


def test_quick_start_typing() -> None:
    code = examples(ROOT / "README.md")[0].code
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
