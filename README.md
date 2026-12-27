# stringent

[![CI](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml/badge.svg)](https://github.com/eddiethedean/stringent/actions/workflows/ci.yml)
[![Python Version](https://img.shields.io/pypi/pyversions/stringent.svg)](https://pypi.org/project/stringent/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Stringent turns formatted strings, JSON objects and regular expression captures into inputs for Pydantic. Declare a parser once and reuse it in models, lists and type adapters.

## Installation

Requires Python 3.11 or later and Pydantic 2.

```bash
pip install stringent
```

## Quick start

A single list can contain strings in several formats alongside ordinary dictionaries.

```python
from typing import Annotated

from pydantic import BaseModel
from stringent import Format, Json


class Person(BaseModel):
    name: str
    age: int


ParsedPerson = Annotated[Person, Json() | Format("{name} | {age}")]


class Team(BaseModel):
    members: list[ParsedPerson]


team = Team.model_validate(
    {
        "members": [
            "Alice | 30",
            '{"name": "Bob", "age": 25}',
            {"name": "Charlie", "age": 35},
        ]
    }
)
print([person.age for person in team.members])
```

**Output:**
```
[30, 25, 35]
```

The pipe operator tries parsers in order. The first successful extraction goes to Pydantic for validation. If a JSON object contains an invalid age, you get a validation error at that field.

## Whole-model parsing

Use `ParsableModel` when the model itself accepts strings. Its `parser` is inherited and also works when the model appears inside another model.

```python
from stringent import Format, Json, ParsableModel


class Reading(ParsableModel):
    parser = Json() | Format("{station}={value}")
    station: str
    value: float


assert Reading.parse("oak=3.5") == Reading.model_validate('{"station":"oak","value":3.5}')
result = Reading.try_parse("oak=unknown")
if result.ok:
    print(result.unwrap().value)
else:
    print(result.partial, result.errors[0].field)
```

**Output:**
```
{'station': 'oak'} value
```

## Documentation

- [Getting started](https://py-stringent.readthedocs.io/en/latest/getting-started/) covers extraction and validation.
- [Basic usage](https://py-stringent.readthedocs.io/en/latest/basic-usage/) covers aliases, chains and optional fields.
- [JSON](https://py-stringent.readthedocs.io/en/latest/json-parsing/) and [regex](https://py-stringent.readthedocs.io/en/latest/regex-parsing/) explain matching behavior.
- [Advanced patterns](https://py-stringent.readthedocs.io/en/latest/advanced-patterns/) covers custom parsers and unions.
- [Error handling](https://py-stringent.readthedocs.io/en/latest/error-handling/) explains typed recovery.
- [FastAPI integration](https://py-stringent.readthedocs.io/en/latest/fastapi-integration/) shows the generated request and response schemas.
- [API reference](https://py-stringent.readthedocs.io/en/latest/api-reference/) lists the public interface.

Upgrading from an earlier release? Read the [0.4.0 migration guide](docs/user-guides/migration-guide.md) and [changelog](CHANGELOG.md) before upgrading.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the locked environment, checks and release process.

```bash
uv sync --locked --all-groups
uv run --no-sync pytest
uv run --no-sync pytest benchmarks
```

Stringent uses [formatparse](https://pypi.org/project/formatparse/) and [Pydantic](https://pydantic.dev/). Released under the [MIT license](LICENSE) by Odos Matthews.
