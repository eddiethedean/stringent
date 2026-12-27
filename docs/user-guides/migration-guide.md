# Migrating from 0.3.1 to 0.4.0

Stringent 0.4.0 requires Python 3.11+, Pydantic 2.5+ and formatparse 0.8.9+. Import parsers from `stringent`. Upgrade the model definitions and their callers together.

## Configure parsing where the text arrives

Set `parser` on a `ParsableModel` for whole records. Attach a parser with `Annotated` to a field that can contain text. Use `|` to combine alternatives in order. Give a field a real default only when omission is valid.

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


assert Record.model_validate("7::Ada | 31").person.age == 31
```

## Update validation and recovery

Call `Record.model_validate(data)` for both strings and dictionaries. For JSON documents use Pydantic’s `model_validate_json`. To collect errors, use `try_validate` and check `result.ok`. Recovery always returns a `ParseResult`. Testing that object directly raises `TypeError`. The `strict` option controls type coercion.

### Nested failures

**Continue with `Record` from the first example.**

```python
result = Record.try_validate("7::Ada | unknown")
assert not result.ok
assert result.partial == {"id": "7"}
print(result.errors[0].field)
```

**Output:**
```
person.age
```

On success, use `result.unwrap()` to obtain the model. On failure, `result.partial` contains unaffected raw fields. An error in a nested object excludes the entire affected input.

## Update custom parsers and exception handling

Implement `_parse(self, value: str)` on a `Parser` subclass. Move extraction logic into that hook and return a dictionary. The inherited `parse()` method is final. See the [custom parser example](../advanced-patterns.md#custom-parsers).

Catch `PatternSyntaxError` for an invalid format or regex. Its parent is now `ParseConfigError`, and a `ValueError` handler no longer catches it. Configuration errors propagate even when a Pydantic union has another branch that accepts the input.

## Audit fallback assumptions

Regexes match the entire trimmed string. Chains stop after the first successful extraction, even if validation fails. Only `ParseMismatch` advances the chain. Search limits abort fallback. See [error handling](../error-handling.md) for details.
