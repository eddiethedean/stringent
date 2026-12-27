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

## Use Pydantic validation errors

Call `Record.model_validate(data)` for both strings and dictionaries. For JSON documents use `Record.model_validate_json(data)`. The `strict` option controls type coercion.

Replace result checks with `try` and `except ValidationError`. A successful call returns a model. On failure, `exc.errors()` lists the problems and their locations. If you need the original record for a retry, keep it in the caller. Validators can transform input, so an error location cannot reliably identify which raw values are safe to reuse.

**Continue with `Record` from the first example.**

```python
from pydantic import ValidationError

try:
    Record.model_validate("7::Ada | unknown")
except ValidationError as exc:
    print(exc.errors()[0]["loc"])
```

**Output:**
```
('person', 'age')
```

## Update custom parsers and exception handling

Implement `_parse(self, value: str)` on a `Parser` subclass. Move extraction logic into that hook and return a dictionary. The inherited `parse()` method is final. See the [custom parser example](../advanced-patterns.md#custom-parsers).

Catch `PatternSyntaxError` for an invalid format or regex. Its parent is now `ParseConfigError`, and a `ValueError` handler no longer catches it. Configuration errors propagate even when a Pydantic union has another branch that accepts the input.

## Audit fallback assumptions

Regexes match the entire trimmed string. Chains stop after the first successful extraction, even if validation fails. Only `ParseMismatch` advances the chain. Search limits abort fallback. See [error handling](../error-handling.md) for details.
