# Fields and collections

## Parse one field

Use `Annotated` to tell Pydantic where a string can appear. Here only the owner needs a parser.

```python
from typing import Annotated
from pydantic import BaseModel
from stringent import Format


class Person(BaseModel):
    name: str
    age: int


ParsedPerson = Annotated[Person, Format("{name} | {age}")]


class Ticket(BaseModel):
    owner: ParsedPerson


ticket = Ticket.model_validate({"owner": "Alice | 30"})
assert ticket.owner.age == 30
assert ticket.model_dump() == {"owner": {"name": "Alice", "age": 30}}
```

A field without a default remains required. Declare `owner: ParsedPerson | None = None` to accept null and omitted values.

## Validate a collection

Use `TypeAdapter` for a list without an enclosing model. Put the parser on the element type so strings and dictionaries can appear in the same list.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format


class Reading(BaseModel):
    station: str
    value: float


ParsedReading = Annotated[Reading, Format("{station}={value}")]
adapter = TypeAdapter(list[ParsedReading])
rows = adapter.validate_python(["oak=3.5", {"station": "pine", "value": 8}])
print([row.value for row in rows])
```

**Output:**
```
[3.5, 8.0]
```

To validate the same collection from a JSON document, pass the document directly to Pydantic.

**Continue with `adapter` from the collection example.**

```python
assert adapter.validate_json('["oak=3.5", {"station":"pine","value":8}]') == rows
```

## Field parsing and aliases

Pydantic resolves aliases before parsing a field. Use `AliasChoices` when a source can supply the same person at different paths.

**Continue with `ParsedPerson` from the first example.**

```python
from pydantic import AliasChoices, AliasPath, Field


class Record(BaseModel):
    owner: ParsedPerson = Field(
        validation_alias=AliasChoices("user", AliasPath("details", "owner"))
    )
    guests: list[ParsedPerson] = Field(default_factory=list)


record = Record.model_validate({"details": {"owner": "Alice | 30"}, "guests": ["Bob | 28"]})
assert record.owner.age == 30
assert record.guests[0].name == "Bob"
```

## Multiple patterns and chaining

Use [parser chains](chaining.md) to accept several formats on one field.

## Optional fields

An [optional placeholder](format-syntax.md#optional-fields) can omit a key. Give the corresponding Pydantic field a default.

## Strict validation

**Continue with `Person` from the first example.**

```python
from pydantic import TypeAdapter

StrictPerson = Annotated[Person, Format("{name} | {age:d}")]
assert TypeAdapter(StrictPerson).validate_python("Ada | 31", strict=True).age == 31
```

With `strict=True` a plain `{age}` yields a string that fails integer validation. The `:d` specifier supplies an integer before validation. Strictness and validator context propagate through nested models.

## Next steps

[Combine multiple formats](chaining.md) or [validate an API request](fastapi-integration.md).
