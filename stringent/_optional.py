"""Build fallback format strings for missing optional fields."""

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from string import Formatter

from stringent.errors import ParseLimitError, PatternSyntaxError

_OPTIONAL = re.compile(r"\{(\w+)\?\}")
_Layout = tuple[tuple[str, str, bool], ...]


def _fields(pattern: str) -> Iterator[tuple[str, str]]:
    """Yield original separators and fields, ending with the trailing literal."""
    start = offset = 0
    try:
        for literal, name, spec, _ in Formatter().parse(pattern):
            # Formatter unescapes literal braces. Slice the source to preserve
            # formatparse spellings such as {x:}, {x!s} and doubled braces.
            offset += len(literal) + literal.count("{") + literal.count("}")
            if name is None:
                continue
            if any(c in (spec or "") or c in name for c in "{}"):
                raise PatternSyntaxError("Nested format specifications cannot use optional fields")
            end = pattern.index("}", offset) + 1
            yield pattern[start:offset], pattern[offset:end]
            start = offset = end
    except ValueError as exc:
        raise PatternSyntaxError(str(exc)) from exc
    yield pattern[start:], ""


def split_pattern(pattern: str) -> tuple[str, Counter[str]]:
    """Normalize optional fields using the same layout as fallback matching."""
    if "?}" not in pattern:
        return pattern, Counter()
    plan = _plan(pattern)
    return plan.normalized, Counter(plan.optional)


def strip_input(pattern: str, value: str) -> str:
    """Trim padding without trimming a separator next to a blank edge field."""
    text = value.strip()
    plan = _plan(pattern)
    if len(plan.tokens) < 2:
        return text
    if not plan.prefix and (plan.tokens[0][-1] or value[:1].isspace()):
        sep = _literal(plan.tokens[1][0])
        marker = sep.strip()
        if (
            marker
            and text[: len(marker)].casefold() == marker.casefold()
            and (not sep[-1].isspace() or len(text) <= len(marker) or text[len(marker)].isspace())
        ):
            text = sep[: len(sep) - len(sep.lstrip())] + text
    if not plan.suffix and (plan.tokens[-1][-1] or value[-1:].isspace()):
        sep = _literal(plan.tokens[-1][0])
        marker = sep.rstrip()
        if marker and (
            text.casefold().endswith(marker.casefold())
            or text.strip().casefold() == marker.strip().casefold()
        ):
            text += sep[len(marker) :]
    return text


def _literal(separator: str) -> str:
    return separator.replace("{{", "{").replace("}}", "}")


@dataclass(frozen=True, slots=True)
class _Plan:
    normalized: str
    optional: tuple[str, ...]
    prefix: str
    suffix: str
    tokens: tuple[tuple[str, str, str, str, bool], ...]
    remaining: tuple[int, ...]
    suffix_check: str | None


@lru_cache(maxsize=128)
def _plan(pattern: str) -> _Plan:
    """Tokenize once per pattern, without caching any caller input."""
    *fields, (suffix, _) = _fields(pattern)
    prefix = fields[0][0] if fields else ""
    names = Counter(token[1:-1].split(":")[0].removesuffix("?") for _, token in fields)
    tokens = []
    normalized: list[str] = []
    optional_names = []
    remaining = [0] * (len(fields) + 1)
    for i, (separator, field) in enumerate(fields):
        optional = _OPTIONAL.fullmatch(field)
        token = field
        if optional:
            optional_names.append(optional[1])
            token = "{" + optional[1] + "}"
        normalized.extend((separator, token))
        if not i:
            separator = ""
        # Only unique, plain names are interchangeable. Repeated names require equality.
        plain = re.fullmatch(r"\{(\w+)\}", token)
        kind = "{}" if plain and names[plain[1]] == 1 else token
        literal = _literal(separator).casefold()
        # formatparse accepts equivalent whitespace. Only prune on a required
        # non-whitespace fragment and leave the full separator to the backend.
        literal = max(literal.split(), key=len, default="")
        # Keep the optional marker until edge padding for the candidate is known.
        tokens.append((separator, literal, field, kind, bool(optional)))
        remaining[i] = int(bool(optional))

    for i in range(len(fields) - 1, -1, -1):
        remaining[i] += remaining[i + 1]

    # A required final typed field keeps its separator whenever a required
    # field precedes it. A wildcard prefix lets the backend validate it once.
    check = None
    if (
        tokens
        and (separator := tokens[-1][0])
        and re.fullmatch(r"\{\w+:[df]\}", tokens[-1][2])
        and any(not item[-1] for item in tokens[:-1])
    ):
        check = "{}" + separator + tokens[-1][2] + suffix
    return _Plan(
        "".join(normalized) + suffix,
        tuple(optional_names),
        prefix,
        suffix,
        tuple(tokens),
        tuple(remaining),
        check,
    )


def suffix_pattern(pattern: str) -> str | None:
    """Return a necessary suffix pattern, if all fallback layouts share one."""
    return _plan(pattern).suffix_check


def variations(pattern: str, value: str) -> Iterator[str]:
    """Prefer more populated layouts and cap work on adversarial mismatches."""
    plan = _plan(pattern)
    tokens, remaining = plan.tokens, plan.remaining
    prefix, suffix = plan.prefix, plan.suffix
    steps = attempts = 0
    text = value.strip().casefold()
    for omitted in range(1, remaining[0] + 1):
        deferred: list[str] = []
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
                # With every capture omitted, padding around the remaining literal
                # is outer whitespace, just like the padding stripped from the input.
                variation = candidate + suffix if layout else (prefix + suffix).strip()
                # Leftmost-first already tries a blank leading optional
                # before a newly exposed required field. At the other end,
                # defer only layouts that restore a blank required suffix.
                # Let an equally populated layout consume it as an optional
                # before trying these, then proceed to shorter layouts.
                if (
                    omitted < remaining[0]
                    and tokens[-1][-1]
                    and not layout[-1][-1]
                    and value[-1:].isspace()
                    and strip_input(variation, value)[-1:].isspace()
                ):
                    deferred.append(variation)
                else:
                    yield variation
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
                        # Optional edge captures can restore separator padding.
                        (*layout, (separator, kind, can_skip)),
                    )
                )
        yield from deferred
