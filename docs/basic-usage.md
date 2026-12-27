# Basic usage

## Field parsing and aliases

Attach the parser where the string appears. Pydantic resolves names and paths before validating the field.

```python
from typing import Annotated
from pydantic import AliasChoices, AliasPath, BaseModel, Field
from stringent import Format, Json


class Person(BaseModel):
    name: str
    age: int


ParsedPerson = Annotated[Person, Json() | Format("{name} | {age}")]


class Record(BaseModel):
    owner: ParsedPerson = Field(
        validation_alias=AliasChoices("user", AliasPath("details", "owner"))
    )
    guests: list[ParsedPerson] = Field(default_factory=list)


record = Record.model_validate(
    {
        "details": {"owner": "Alice | 30"},
        "guests": ['{"name": "Bob", "age": 28}'],
    }
)
assert record.owner.age == 30
assert record.guests[0].name == "Bob"
assert record.model_dump()["owner"] == {"name": "Alice", "age": 30}
```

A field with no default remains required. Declare `owner: ParsedPerson | None = None` to accept both null and omitted values.

## Multiple patterns and chaining

```python
parser = Json() | Format("{name} | {age}") | Format("{name}, {age}")
assert parser.parse("Ada, 31") == {"name": "Ada", "age": "31"}
```

The first successful extraction wins. Only `ParseMismatch` advances the chain. Put specific formats before broader ones. A single `{text}` can capture an entire line.

## Optional fields

```python
address = Format("{street}, {unit?}, {city}")
assert address.parse("Main St, London") == {"street": "Main St", "city": "London"}
assert address.parse("Main St, 4, London")["unit"] == "4"
assert address.parse("Main St, , London") == {"street": "Main St", "city": "London"}
```

`{unit?}` omits a missing or blank capture. The corresponding Pydantic field needs a default to allow omission. Use `unit: str | None = None` when appropriate.

The full layout is tried first. Shorter layouts keep as many fields as possible, preferring earlier optional positions on ties. Each retained field after the first keeps the separator immediately before it. Ambiguous searches stop after 256 fallback layouts or 32,768 search steps.

## Strict validation

```python
from pydantic import TypeAdapter

StrictPerson = Annotated[Person, Format("{name} | {age:d}")]
assert TypeAdapter(StrictPerson).validate_python("Ada | 31", strict=True).age == 31
```

With `strict=True` a plain `{age}` yields a string that fails integer validation. The `:d` specifier supplies an integer before validation. Strictness and validator context propagate through nested models.
