# Regex parsing

`Regex` requires at least one named group. It applies `fullmatch` to the trimmed input. It trims captured strings and omits unmatched optional groups.

```python
from stringent import Regex

log = Regex(r"(?P<level>[A-Z]+) (?P<message>.+?)(?: #(?P<code>\d+))?")
assert log.parse("INFO Ready") == {"level": "INFO", "message": "Ready"}
assert log.parse("ERROR Timeout #504")["code"] == "504"
```

## Matching all the input

A prefix alone cannot win a chain. Match extra content explicitly if you want to consume it.

```python
from stringent import Format, Regex

parser = Regex(r"(?P<id>\d+)") | Format("{id}:{name}")
assert parser.parse("42:Alice") == {"id": "42", "name": "Alice"}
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
