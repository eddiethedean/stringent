"""Generate the public signature reference from the installed package."""

import argparse
import inspect
import re
from collections.abc import Callable
from pathlib import Path
from string import Template

import stringent

TARGET = Path("docs/api-reference.md")


def signature(obj: Callable[..., object]) -> str:
    """Show public input types, excluding module paths."""
    sig = inspect.signature(obj)
    return re.sub(r"(?:stringent\.\w+|collections\.abc|typing)\.|~(?=\w)", "", str(sig))


def render() -> str:
    template = Template(Path(__file__).with_name("api-reference.md").read_text())
    parsers = (stringent.Format, stringent.Regex, stringent.Json)
    return template.substitute(
        {cls.__name__: cls.__name__ + signature(cls) for cls in parsers},
        parse="parse" + signature(stringent.Parser.parse),
        _parse="_parse" + signature(stringent.Parser._parse),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    if cli.parse_args().check:
        if TARGET.read_text() != render():
            raise SystemExit("Refresh signatures with python -m scripts.reference on Python 3.11")
    else:
        TARGET.write_text(render())
