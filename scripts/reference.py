"""Generate the public signature reference from the installed package."""

import argparse
import inspect
import re
from collections.abc import Callable
from dataclasses import is_dataclass
from pathlib import Path
from typing import get_type_hints

import stringent

TARGET = Path("docs/signatures.md")


def signature(obj: Callable[..., object]) -> str:
    """Show public input types, excluding serialization metadata and module paths."""
    sig = inspect.signature(obj)
    if isinstance(obj, type) and is_dataclass(obj):
        hints = get_type_hints(obj.__init__)
        sig = sig.replace(
            parameters=[
                param.replace(annotation=hints.get(param.name, param.annotation))
                for param in sig.parameters.values()
            ]
        )
    return re.sub(r"(?:stringent\.\w+|collections\.abc|typing)\.|~(?=\w)", "", str(sig))


def render() -> str:
    lines = ["# Public signatures", "", "Generated from the public exports of `stringent`.", ""]
    for name in stringent.__all__:
        obj = getattr(stringent, name)
        lines.extend([f"## `{name}`", "", (inspect.getdoc(obj) or "").split("\n")[0], ""])
        if isinstance(obj, type) and is_dataclass(obj):
            lines.extend([f"`{name}{signature(obj)}`", ""])
        if obj is stringent.ParseResult:
            lines.extend(["### `ok: bool`", "", inspect.getdoc(obj.ok) or "", ""])
        if (
            isinstance(obj, type)
            and issubclass(obj, stringent.Parser)
            and obj is not stringent.Parser
        ):
            lines.extend(["Inherits [`Parser.parse()`](#parser).", ""])
        for method in ("parse", "_parse", "try_validate", "unwrap"):
            if method == "_parse" and obj is not stringent.Parser:
                continue
            if method in vars(obj):
                fn = getattr(obj, method)
                lines.extend(
                    [
                        f"### `{method}{signature(fn)}`",
                        "",
                        (inspect.getdoc(fn) or "").split("\n")[0],
                        "",
                    ]
                )
    return "\n".join(lines)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    if cli.parse_args().check:
        if TARGET.read_text() != render():
            raise SystemExit("Refresh signatures with python -m scripts.reference on Python 3.11")
    else:
        TARGET.write_text(render())
