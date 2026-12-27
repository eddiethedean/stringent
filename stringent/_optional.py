"""Build fallback format strings for missing optional fields."""

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache

from stringent._cache import compile_variation
from stringent.errors import ParseLimitError

# Skip escaped braces and retain the full field syntax, including format specs.
_TOKEN = re.compile(r"\{\{|\}\}|(\{[^{}]*\})")
_OPTIONAL = re.compile(r"\{(\w+)\?\}")
_Layout = tuple[tuple[str, str], ...]


def split_pattern(pattern: str) -> tuple[str, set[str]]:
    """Normalize optional placeholders without changing escaped literals."""
    if "?}" not in pattern:
        return pattern, set()
    names: set[str] = set()

    def normalize(token: re.Match[str]) -> str:
        match = _OPTIONAL.fullmatch(token[0])
        if not match:
            return token[0]
        names.add(match[1])
        return "{" + match[1] + "}"

    return _TOKEN.sub(normalize, pattern), names


def strip_input(pattern: str, value: str) -> str:
    """Trim padding without trimming a separator next to a blank optional field."""
    text = value.strip()
    # Stripping "Bob | " or reading "Bob |" should give the same blank field.
    # Restore only the outer padding of a non-whitespace delimiter.
    first = re.match(r"\{\w+\?\}(\s+)([^{}\s][^{}]*)\{", pattern)
    last = re.search(r"\}([^{}]*[^{}\s])(\s+)\{\w+\?\}$", pattern)
    if first:
        # The backend accepts any whitespace after the delimiter. Preserve
        # that whitespace while restoring just the padding lost on the left.
        marker = first[2].rstrip()
        if text.startswith(marker) and (
            marker == first[2] or len(text) == len(marker) or text[len(marker)].isspace()
        ):
            text = first[1] + text
    if last and (text.endswith(last[1]) or text.strip() == last[1].strip()):
        text += last[2]
    return text


@dataclass(frozen=True, slots=True)
class _Plan:
    prefix: str
    suffix: str
    tokens: tuple[tuple[str, str, str, str, bool], ...]
    remaining: tuple[int, ...]
    suffix_check: str | None


@lru_cache(maxsize=128)
def _plan(pattern: str) -> _Plan:
    """Tokenize once per pattern, without caching any caller input."""
    fields = [match for match in _TOKEN.finditer(pattern) if match[1]]
    prefix = pattern[: fields[0].start()]
    suffix = pattern[fields[-1].end() :]
    names = Counter(field[0][1:-1].split(":")[0].removesuffix("?") for field in fields)
    tokens = []
    previous_end = fields[0].start()
    remaining = [0] * (len(fields) + 1)
    for i, field in enumerate(fields):
        separator = pattern[previous_end : field.start()]
        previous_end = field.end()
        optional = _OPTIONAL.fullmatch(field[0])
        token = "{" + optional[1] + "}" if optional else field[0]
        # Only unique, plain names are interchangeable. Repeated names require equality.
        plain = re.fullmatch(r"\{(\w+)\}", token)
        kind = "{}" if plain and names[plain[1]] == 1 else token
        literal = separator.replace("{{", "{").replace("}}", "}").casefold()
        # formatparse accepts equivalent whitespace. Only prune on a required
        # non-whitespace fragment and leave the full separator to the backend.
        literal = max(literal.split(), key=len, default="")
        tokens.append((separator, literal, token, kind, bool(optional)))
        remaining[i] = int(bool(optional))

    for i in range(len(fields) - 1, -1, -1):
        remaining[i] += remaining[i + 1]

    # A required final typed field keeps its separator whenever a required
    # field precedes it. A wildcard prefix lets the backend validate it once.
    separator, _, token, _, _ = tokens[-1]
    check = None
    if (
        separator
        and re.fullmatch(r"\{\w+:[df]\}", token)
        and any(not item[-1] for item in tokens[:-1])
    ):
        check = "{}" + separator + token + suffix
    return _Plan(prefix, suffix, tuple(tokens), tuple(remaining), check)


def possible_suffix(pattern: str, text: str) -> bool:
    check = _plan(pattern).suffix_check
    return check is None or "\n" in text or compile_variation(check).parse(text) is not None


def variations(pattern: str, value: str) -> Iterator[str]:
    """Prefer more populated layouts and cap work on adversarial mismatches."""
    plan = _plan(pattern)
    tokens, remaining = plan.tokens, plan.remaining
    prefix, suffix = plan.prefix, plan.suffix
    steps = attempts = 0
    text = value.casefold()
    for omitted in range(1, remaining[0] + 1):
        # Track just the pending branches and a bounded set of equivalent prefixes.
        stack: list[tuple[int, int, int, str, _Layout]] = [(0, omitted, 0, prefix, ())]
        seen: set[tuple[int, _Layout]] = set()
        while stack:
            index, skip, offset, candidate, layout = stack.pop()
            if (index, layout) in seen:
                continue
            if len(seen) >= 1024:
                seen.clear()
            seen.add((index, layout))
            steps += 1
            if steps > 32768:
                raise ParseLimitError("Optional pattern exceeded 32768 search steps")
            if index == len(tokens):
                attempts += 1
                if attempts > 256:
                    raise ParseLimitError("Optional pattern exceeded 256 fallback layouts")
                yield candidate + suffix
                continue

            separator, literal, token, kind, can_skip = tokens[index]
            if can_skip and skip:
                stack.append((index + 1, skip - 1, offset, candidate, layout))
            if skip > remaining[index + 1]:
                continue
            # Push inclusion last so the leftmost optional wins ties.
            if not layout:
                separator = literal = ""
            start = text.find(literal, offset)
            if start >= 0:
                stack.append(
                    (
                        index + 1,
                        skip,
                        start + len(literal),
                        candidate + separator + token,
                        (*layout, (separator, kind)),
                    )
                )
