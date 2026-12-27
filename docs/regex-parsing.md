# Regex parsing

`Regex` requires at least one named group. It applies `fullmatch` to the trimmed input. It trims captured strings and omits unmatched optional groups.

```python
from stringent import Regex

log = Regex(r"(?P<level>[A-Z]+) (?P<message>.+?)(?: #(?P<code>\d+))?")
assert log.parse("INFO Worker connected") == {"level": "INFO", "message": "Worker connected"}
assert log.parse("ERROR Upstream timeout #504")["code"] == "504"
```

## Checking a string or extracting fields

Use Pydantic’s `Field(pattern=...)` when a code such as `"AB-007"` should stay a string. Use Stringent’s `Regex` when the prefix and number have separate meanings.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter
from stringent import Regex


class Label(BaseModel):
    code: str = Field(pattern=r"^[A-Z]{2}-[0-9]{3}$")


class Part(BaseModel):
    prefix: str
    number: int


ParsedPart = Annotated[Part, Regex(r"(?P<prefix>[A-Z]{2})-(?P<number>[0-9]{3})")]
part_adapter = TypeAdapter(ParsedPart)

assert Label(code="AB-007").code == "AB-007"
assert part_adapter.validate_python("AB-007") == Part(prefix="AB", number=7)
```

The anchored pattern on `Label.code` rejects surrounding spaces by default. Stringent’s `Regex` trims the input before matching, so `part_adapter` accepts the padded code.

**Continue with `Label` and `part_adapter` above.**

```python
from pydantic import ValidationError

padded = " AB-007 "
assert part_adapter.validate_python(padded) == Part(prefix="AB", number=7)

try:
    Label(code=padded)
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "string_pattern_mismatch"
else:
    raise AssertionError("Expected Label to reject surrounding spaces")
```

With `re.fullmatch()`, you would check the match and pass `match.groupdict()` to Pydantic yourself. Reusing `ParsedPart` makes that step part of validation, including when another model contains a list of parts.

## Matching all the input

A prefix alone cannot win a chain. Match extra content explicitly if you want to consume it.

```python
from stringent import Format, Regex

parser = Regex(r"(?P<id>\d+)") | Format("{id}:{name}")
assert parser.parse("1042:Leah Park") == {"id": "1042", "name": "Leah Park"}
```

## Invalid patterns

```python
# example: raises PatternSyntaxError
from stringent import Regex

Regex(r"(\d+)")
```

Unnamed captures do not provide field names. Use `(?P<id>...)` to map text to an `id` field. Pydantic can convert the captured string to an integer in its default validation mode.

## Next steps

[Combine parsers](chaining.md) or [write a custom parser](advanced-patterns.md#custom-parsers).
