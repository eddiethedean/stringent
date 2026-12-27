# Stringent

Stringent lets Pydantic accept strings alongside structured input. Use `Format` for delimited text, `Json` for JSON objects and `Regex` for named captures. Combine them with `|` in the order you want to try them.

```python
from stringent import Format, Json

location = Json() | Format("{city}, {country}")
assert location.parse("Lima, Peru") == location.parse('{"city":"Lima","country":"Peru"}')
```

## Choose an entry point

| Task | Start here |
| --- | --- |
| Extract a dictionary or validate a single model | [Getting started](getting-started.md) |
| Reuse a parsed type in collections | [Basic usage](basic-usage.md) |
| Handle JSON or log lines | [JSON](json-parsing.md) and [regex](regex-parsing.md) |
| Collect diagnostics and preserve partial input | [Error handling](error-handling.md) |
| Write a custom parser | [Advanced patterns](advanced-patterns.md) |
| Use request and response schemas | [FastAPI integration](fastapi-integration.md) |
| Move a project to 0.4.0 | [Migration guide](user-guides/migration-guide.md) |

The [API reference](api-reference.md) and [generated signatures](signatures.md) cover the public package.
