# Stringent

[![PyPI version](https://img.shields.io/pypi/v/stringent)](https://pypi.org/project/stringent/)
[![Python versions](https://img.shields.io/pypi/pyversions/stringent)](https://pypi.org/project/stringent/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063)](https://docs.pydantic.dev/latest/)
[![Typed](https://img.shields.io/badge/typing-typed-blue)](https://github.com/eddiethedean/stringent/blob/main/stringent/py.typed)
[![CI](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml/badge.svg)](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml)
[![Documentation status](https://readthedocs.org/projects/py-stringent/badge/?version=latest)](https://py-stringent.readthedocs.io/en/latest/)
[![MIT license](https://img.shields.io/badge/license-MIT-yellow)](https://github.com/eddiethedean/stringent/blob/main/LICENSE)

**Parse strings directly into validated Pydantic models.**

`"Alice | 30 | London"` → `Person(name='Alice', age=30, city='London')`

Stringent lets the same field accept delimited text, JSON strings, regex matches and ordinary dictionaries. Declare the accepted formats once and reuse them across models, lists and APIs.

## Installation

Requires Python 3.11 or later. Pip installs Pydantic 2 and formatparse automatically.

```bash
pip install stringent
```

## Quick start

Give a model a `parser` to accept a whole record as a string.

```python
from stringent import Format, ParsableModel


class Person(ParsableModel):
    parser = Format("{name} | {age} | {city}")
    name: str
    age: int
    city: str


person = Person.parse("Alice | 30 | London")
print(repr(person))
```

**Output:**
```
Person(name='Alice', age=30, city='London')
```

### Extraction and validation

`Format` extracts a dictionary. Plain placeholders capture strings. Pydantic converts `"30"` to the integer `30` because `Person.age` is typed as `int`. To extract an integer directly, use `{age:d}`.

```python
from stringent import Format

assert Format("{name} | {age}").parse("Alice | 30") == {"name": "Alice", "age": "30"}
assert Format("{name} | {age:d}").parse("Alice | 30") == {"name": "Alice", "age": 30}
```

## Why Stringent?

- **Legacy records** — Read delimited text into models you already validate.
- **APIs** — Accept a JSON string or a dictionary in the same request field.
- **Logs** — Map named regex captures to model fields.
- **Data pipelines** — Keep unaffected input fields when a record fails validation.

## Working with existing Pydantic models

Keep your existing `BaseModel` classes. Use `Annotated` to attach a parser only where you expect a string.

```python
from typing import Annotated

from pydantic import BaseModel
from stringent import Format, Json


class Member(BaseModel):
    name: str
    age: int


ParsedMember = Annotated[Member, Json() | Format("{name} | {age}")]


class Team(BaseModel):
    members: list[ParsedMember]


team = Team.model_validate(
    {
        "members": [
            "Alice | 30",
            '{"name": "Bob", "age": 25}',
            {"name": "Charlie", "age": 35},
        ]
    }
)
print([member.age for member in team.members])
```

**Output:**
```
[30, 25, 35]
```

### How multiple formats work

The `|` between parsers tries them from left to right. The `|` inside the format string is a literal delimiter. Dictionaries go straight to Pydantic.

The first successful extraction wins. If the JSON object for Bob contains an invalid age, Pydantic reports the error at `members.1.age`. Stringent won't try to reinterpret that object as delimited text.

## Parser reference

| Feature | Example | Behavior |
| --- | --- | --- |
| Named fields | `Format("{name}, {age}")` | Captures text by field name |
| Typed fields | `Format("{name}, {age:d}")` | Extracts an integer age |
| Optional fields | `Format("{name}, {age?}")` | Omits a missing or blank age |
| JSON objects | `Json()` | Decodes a JSON object string |
| Regular expressions | `Regex(r"id=(?P<id>\d+)")` | Matches the entire trimmed input |
| Multiple formats | `Json() \| Format("{name}, {age}")` | Tries JSON first |
| Reusable types | `Annotated[Member, Json()]` | Parses a field before validation |
| Collections | `list[ParsedMember]` | Validates each item independently |

Import `Format`, `Json` and `Regex` from `stringent`. If a capture can be omitted, give the corresponding model field a default such as `age: int | None = None`.

## Error recovery

Use the `Person` model from the quick start to inspect a bad record without stopping a batch.

```python
result = Person.try_parse("Alice | invalid | London")
if result.ok:
    print(result.unwrap())
else:
    print("Partial data:", dict(result.partial))
    for error in result.errors:
        print(f"{error.field}: {error.error}")
```

**Output:**
```
Partial data: {'name': 'Alice', 'city': 'London'}
age: Input should be a valid integer, unable to parse string as an integer
```

`partial` contains the original, unvalidated values of unaffected fields. A nested error excludes the whole affected field.

| Model method | Input | On failure |
| --- | --- | --- |
| `parse()` | String | Raises an exception |
| `model_validate()` | String or structured input | Raises an exception |
| `try_parse()` | String | Returns a `ParseResult` with errors |
| `try_validate()` | String or structured input | Returns a `ParseResult` with errors |

## Documentation

- [Getting started](https://py-stringent.readthedocs.io/en/latest/getting-started/) and [basic usage](https://py-stringent.readthedocs.io/en/latest/basic-usage/)
- [JSON](https://py-stringent.readthedocs.io/en/latest/json-parsing/), [regex](https://py-stringent.readthedocs.io/en/latest/regex-parsing/) and [custom parsers](https://py-stringent.readthedocs.io/en/latest/advanced-patterns/#custom-parsers)
- [Error handling](https://py-stringent.readthedocs.io/en/latest/error-handling/) and [FastAPI integration](https://py-stringent.readthedocs.io/en/latest/fastapi-integration/)
- [API reference](https://py-stringent.readthedocs.io/en/latest/api-reference/)

Upgrading? See the [0.4.0 migration guide](https://py-stringent.readthedocs.io/en/latest/user-guides/migration-guide/) and [changelog](https://github.com/eddiethedean/stringent/blob/main/CHANGELOG.md).

## Contributing and license

Contributions are welcome. The [contributor guide](https://github.com/eddiethedean/stringent/blob/main/CONTRIBUTING.md) covers setup, tests and benchmarks.

Stringent uses [formatparse](https://pypi.org/project/formatparse/) and [Pydantic](https://pydantic.dev/). Released under the [MIT license](https://github.com/eddiethedean/stringent/blob/main/LICENSE) by Odos Matthews.
