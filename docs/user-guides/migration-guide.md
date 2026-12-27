# Migrating to 0.4.0

This release requires Python 3.11 or newer, Pydantic 2 and formatparse 0.8.8 or newer. Import from `stringent`. The `stringent.parser` compatibility module has been removed.

## Replace parser factories

| Previous spelling | 0.4.0 |
| --- | --- |
| `parse(pattern)` or `ParsePattern(pattern)` | `Format(pattern)` |
| `parse_json()` | `Json()` |
| `parse_regex(pattern)` | `Regex(pattern)` |
| `ChainedParsePattern(patterns)` | `Chain(patterns)` or `a \| b` |
| `JsonParsableModel` | `ParsableModel` with `parser = Json()` |
| `_model_parse_pattern`, `_json_parse` or draft `ParseConfig` | One class-level `parser`, optionally a chain |
| `Model.parse(text, pattern=...)` | `Model.parse(text, parser=Format(...))` |
| `Model.parse_json(text)` or `Model.from_json(text)` | `Model.model_validate_json(text)` |
| `parse_with_recovery` and `model_validate_with_recovery` | `try_parse` and `try_validate` |
| `ParseErrorDetail` dictionaries | `ParseError` attributes |

## Move defaults into annotations

Replace `person: Person = parse("{name} | {age}")` with metadata. Use an ordinary `BaseModel` when only the field needs parsing.

```python
from typing import Annotated
from pydantic import BaseModel
from stringent import Format, Json, ParsableModel


class Person(BaseModel):
    name: str
    age: int


class Record(ParsableModel):
    parser = Json() | Format("{id}::{person}")
    id: int
    person: Annotated[Person, Format("{name} | {age}")]


assert Record.parse("7::Ada | 31").person.age == 31
```

Missing fields are required unless given a real default. Replace `pattern=` overrides with `parser=`. Whole-model configuration applies to nested fields, collections and direct validation.

## Update error handling

**Continue with `Record` from the previous example.**

```python
result = Record.try_parse("7::Ada | unknown")
assert not result.ok
assert result.partial == {"id": "7"}
assert result.errors[0].field == "person.age"
```

Check `result.ok` instead of testing the result's truthiness. Replace `result.data` with `result.partial`, and `error["field"]` with `error.field`. On success, use `result.unwrap()`. Use `parse` or `model_validate` when failures should raise. The `strict` keyword controls Pydantic coercion.

## Audit fallback assumptions

Regexes now match the entire trimmed string. Chains stop after the first successful extraction, even if validation fails. Update custom parsers to raise `ParseMismatch` for mismatches. Arbitrary `ValueError` exceptions no longer select the next parser. Search limits abort fallback. See [error handling](../error-handling.md) for details.
