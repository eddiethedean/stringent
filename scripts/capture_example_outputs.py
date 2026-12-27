"""Run with python -m scripts.capture_example_outputs."""

import json

from scripts.examples import PAGES, ROOT, run

if __name__ == "__main__":
    print(json.dumps({str(path.relative_to(ROOT)): run(path) for path in PAGES}, indent=2))
