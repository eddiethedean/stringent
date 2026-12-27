# Stringent

[![PyPI version](https://img.shields.io/pypi/v/stringent)](https://pypi.org/project/stringent/)
[![Python versions](https://img.shields.io/pypi/pyversions/stringent)](https://pypi.org/project/stringent/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063)](https://docs.pydantic.dev/latest/)
[![Typed](https://img.shields.io/badge/typing-typed-blue)](https://github.com/eddiethedean/stringent/blob/main/stringent/py.typed)
[![CI](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml/badge.svg)](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml)
[![Documentation status](https://readthedocs.org/projects/py-stringent/badge/?version=latest)](https://py-stringent.readthedocs.io/en/latest/)
[![MIT license](https://img.shields.io/badge/license-MIT-yellow)](https://github.com/eddiethedean/stringent/blob/main/LICENSE)

**String pattern parsing for Pydantic.**

Turn strings into validated Pydantic models using format patterns and regular expressions. Compose parsers, handle optional fields, and preserve Pydantic’s validation errors.

`"Alice | 30 | London"` → `Person(name='Alice', age=30, city='London')`

## Installation

Requires Python 3.11 or later. Pip installs Pydantic 2.14.4 or later and formatparse 0.8.9 or later automatically.

```bash
python -m pip install stringent
```

## Quick start

Attach a format to an ordinary Pydantic model with `Annotated`. Reuse the same type in lists, API requests or a standalone `TypeAdapter`.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format


class Person(BaseModel):
    name: str
    age: int
    city: str


ParsedPerson = Annotated[Person, Format("{name} | {age} | {city}")]
person_adapter = TypeAdapter(ParsedPerson)

person = person_adapter.validate_python("Alice | 30 | London")
assert person == person_adapter.validate_python({"name": "Alice", "age": 30, "city": "London"})
print(repr(person))
```

**Output:**
```
Person(name='Alice', age=30, city='London')
```

## Choose an interface

| Task | Start with |
| --- | --- |
| Extract a dictionary | `Format(pattern).parse(text)` |
| Validate a standalone record | `TypeAdapter(ParsedPerson).validate_python(data)` |
| Parse one field on an existing model | `Annotated[Member, Format(pattern)]` |
| Validate a list without a wrapper model | `TypeAdapter(list[ParsedMember]).validate_python(rows)` |
| Accept several text formats | `Format(first) \| Format(second)` |
| Decode a JSON-encoded field | Pydantic’s `Json[T]` |
| Accept JSON object strings and text patterns together | Stringent’s `Json() \| Format(pattern)` |
| Inspect validation errors | Catch Pydantic’s `ValidationError` and call `exc.errors()` |
| Validate a complete JSON document | Pydantic’s `model_validate_json` |

## Extraction and validation

`Format` extracts a dictionary. Plain placeholders capture strings. Pydantic converts `"30"` to the integer `30` because `Person.age` is typed as `int`. To extract an integer directly, use `{age:d}`.

```python
from stringent import Format

assert Format("{name} | {age}").parse("Alice | 30") == {"name": "Alice", "age": "30"}
assert Format("{name} | {age:d}").parse("Alice | 30") == {"name": "Alice", "age": 30}
```

See [format syntax](https://py-stringent.readthedocs.io/en/latest/format-syntax/) for separators and optional fields. The spaces in `"Alice | 30"` matter. Use `"{name}|{age}"` to accept `"Alice|30"` too.

## Why Stringent?

If you only need to split one record, `parse`, `formatparse`, or Python’s `re` may be enough. Stringent helps when **the same Pydantic type should accept both text and structured data** wherever you use it.

| Approach | What you get | What Stringent adds |
| --- | --- | --- |
| `parse` or `formatparse` | Named values from a format string | `Format` uses `formatparse` and passes the fields to Pydantic during validation. |
| Python’s `re` | A match with named captures | `Regex` maps captures to model fields and reports a mismatch at the input’s location. |
| Pydantic’s `Field(pattern=...)` | A string that satisfies a regex constraint | `Regex` can turn one string into several independently validated fields. |
| A custom Pydantic validator | Reusable input logic with `Annotated` and `BeforeValidator` | Chain parsers with `\|`. Only `ParseMismatch` advances the chain. |

Stringent also includes strings in the generated input schema for parsed models and fields. Pydantic’s `ValidationError` preserves field names and list indices when validation fails.

For example, a team can receive pipe-delimited records, comma-delimited records, and dictionaries in the same list. Declare the accepted formats once on the member type. If the second member has an invalid age, Pydantic identifies `members.1.age`.

## Working with existing Pydantic models

Keep your existing `BaseModel` classes. Use `Annotated` to attach a parser only where you expect a string.

```python
from typing import Annotated

from pydantic import BaseModel
from stringent import Format


class Member(BaseModel):
    name: str
    age: int


member_pattern = Format("{name} | {age}") | Format("{name}, {age}")
ParsedMember = Annotated[Member, member_pattern]


class Team(BaseModel):
    members: list[ParsedMember]


team = Team.model_validate(
    {
        "members": [
            "Alice | 30",
            "Bob, 25",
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

The first successful extraction wins. If Bob’s age is invalid, Pydantic reports the field error and Stringent stops trying alternatives.

**Continue with `Team` from “Working with existing Pydantic models”.**

```python
from pydantic import ValidationError

try:
    Team.model_validate({"members": ["Alice | 30", "Bob, unknown"]})
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("members", 1, "age")
else:
    raise AssertionError("Expected an invalid age")
```

See [parser chains](https://py-stringent.readthedocs.io/en/latest/chaining/) for fallback rules and [best practices](https://py-stringent.readthedocs.io/en/latest/user-guides/best-practices/) for ordering parsers.

## Where JSON fits

For a complete JSON document, use `Model.model_validate_json()` or `TypeAdapter.validate_json()`. For a field that always contains encoded JSON, use `pydantic.Json[T]`. Both use Pydantic’s JSON validation rules.

Use `stringent.Json()` in a chain when the same string could contain a JSON object or a text record. It extracts a dictionary for Pydantic to validate as Python input.

**Continue with `Member` and `member_pattern` from “Working with existing Pydantic models”.**

```python
from pydantic import TypeAdapter
from stringent import Json

MixedMember = Annotated[Member, Json() | member_pattern]
members = TypeAdapter(list[MixedMember]).validate_python(['{"name":"Ada","age":31}', "Bob, 25"])
assert [member.age for member in members] == [31, 25]
```

For text records inside JSON, set extra-field and alias rules on the record model. Per-call `extra`, `by_alias` and `by_name` apply to structured objects and simple text records. Text records with dates or custom validators use the model’s settings. See [validation options](https://py-stringent.readthedocs.io/en/latest/json-parsing/#validation-options).

See [JSON with Pydantic](https://py-stringent.readthedocs.io/en/latest/json-parsing/) for strict validation and nested examples.

## Parser reference

| Feature | Example | Behavior |
| --- | --- | --- |
| Named fields | `Format("{name}, {age}")` | Captures text by field name |
| Typed fields | `Format("{name}, {age:d}")` | Extracts an integer age |
| Optional fields | `Format("{name}, {age?}")` | Omits a missing or blank age |
| JSON objects | `Json()` | Decodes a JSON object string |
| Regular expressions | `Regex(r"id=(?P<id>\d+)")` | Matches the entire trimmed input |
| Multiple formats | `Json() \| Format("{name}, {age}")` | Tries JSON first |
| Reusable types | `Annotated[Member, member_pattern]` | Parses a field before validation |
| Collections | `list[ParsedMember]` | Validates each item independently |

Import `Format`, `Json` and `Regex` from `stringent`. If a capture can be omitted, give the corresponding model field a default such as `age: int | None = None`.

For a [custom parser](https://py-stringent.readthedocs.io/en/latest/advanced-patterns/#custom-parsers), subclass `Parser` and implement `_parse()`. Callers use the same `parse()` method as the built-in parsers.

## Handling invalid records

For a batch, validate one row at a time and catch Pydantic’s `ValidationError`. The application decides whether to skip a row, store it for inspection, or stop processing.

**Continue with `person_adapter` from “Quick start”.**

```python
from pydantic import ValidationError

rows = ["Alice | invalid | London", "Bob | 25 | Paris"]
people = []
for line, row in enumerate(rows, start=1):
    try:
        people.append(person_adapter.validate_python(row))
    except ValidationError as exc:
        for issue in exc.errors():
            print(line, issue["loc"], issue["type"])

assert [person.name for person in people] == ["Bob"]
```

**Output:**
```
1 ('age',) int_parsing
```

See the [failure matrix](https://py-stringent.readthedocs.io/en/latest/error-handling/#failure-matrix) for error codes. `ParseLimitError` and `ParseConfigError` propagate separately.

## Documentation

- [Quick reference](https://py-stringent.readthedocs.io/en/latest/user-guides/quick-reference/) and [troubleshooting](https://py-stringent.readthedocs.io/en/latest/user-guides/troubleshooting/)
- [Format syntax](https://py-stringent.readthedocs.io/en/latest/format-syntax/), [parser chains](https://py-stringent.readthedocs.io/en/latest/chaining/) and [best practices](https://py-stringent.readthedocs.io/en/latest/user-guides/best-practices/)
- [Getting started](https://py-stringent.readthedocs.io/en/latest/getting-started/) and [fields and collections](https://py-stringent.readthedocs.io/en/latest/basic-usage/)
- [JSON](https://py-stringent.readthedocs.io/en/latest/json-parsing/), [regex](https://py-stringent.readthedocs.io/en/latest/regex-parsing/) and [custom parsers](https://py-stringent.readthedocs.io/en/latest/advanced-patterns/#custom-parsers)
- [Error handling](https://py-stringent.readthedocs.io/en/latest/error-handling/) and [FastAPI integration](https://py-stringent.readthedocs.io/en/latest/fastapi-integration/)
- [API reference](https://py-stringent.readthedocs.io/en/latest/api-reference/)

Upgrading? See the [0.4.0 migration guide](https://py-stringent.readthedocs.io/en/latest/user-guides/migration-guide/) and [changelog](https://github.com/eddiethedean/stringent/blob/main/CHANGELOG.md).

## Contributing and license

See the [roadmap to 1.0.0](https://github.com/eddiethedean/stringent/blob/main/ROADMAP.md) for planned improvements and release criteria.

Contributions are welcome. The [contributor guide](https://github.com/eddiethedean/stringent/blob/main/CONTRIBUTING.md) covers setup, tests and benchmarks.

Stringent uses [formatparse](https://pypi.org/project/formatparse/) and [Pydantic](https://pydantic.dev/). Released under the [MIT license](https://github.com/eddiethedean/stringent/blob/main/LICENSE) by Odos Matthews.
