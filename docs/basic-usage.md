# Fields and collections

## Parse one field

Use `Annotated` to tell Pydantic where a string can appear. A help desk receives the ticket owner as a display name followed by an employee ID.

```python
from typing import Annotated
from pydantic import BaseModel
from stringent import Format


class Employee(BaseModel):
    name: str
    employee_id: int


ParsedEmployee = Annotated[Employee, Format("{name} | {employee_id}")]


class Ticket(BaseModel):
    owner: ParsedEmployee


ticket = Ticket.model_validate({"owner": "Leah Park | 1042"})
assert ticket.owner.employee_id == 1042
assert ticket.model_dump() == {"owner": {"name": "Leah Park", "employee_id": 1042}}
```

A field without a default remains required. Declare `owner: ParsedEmployee | None = None` to accept null and omitted values.

## Validate a collection

Use `TypeAdapter` for a list without an enclosing model. Put the parser on the element type so strings and dictionaries can appear in the same list.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter
from stringent import Format


class Reading(BaseModel):
    sensor: str
    humidity: float = Field(ge=0, le=100)


ParsedReading = Annotated[Reading, Format("{sensor}={humidity}%")]
adapter = TypeAdapter(list[ParsedReading])
rows = adapter.validate_python(["north-01=63.5%", {"sensor": "roof-01", "humidity": 48}])
assert adapter.validate_json('["north-01=63.5%", {"sensor":"roof-01","humidity":48}]') == rows
print([row.humidity for row in rows])
```

**Output:**
```
[63.5, 48.0]
```

## Field parsing and aliases

Pydantic resolves aliases before parsing a field. Use `AliasChoices` when a source can supply the same employee at different paths.

```python
from typing import Annotated
from pydantic import AliasChoices, AliasPath, BaseModel, Field
from stringent import Format


class Contact(BaseModel):
    name: str
    employee_id: int


ParsedContact = Annotated[Contact, Format("{name} | {employee_id}")]


class Incident(BaseModel):
    owner: ParsedContact = Field(
        validation_alias=AliasChoices("user", AliasPath("details", "owner"))
    )
    watchers: list[ParsedContact] = Field(default_factory=list)


record = Incident.model_validate(
    {"details": {"owner": "Leah Park | 1042"}, "watchers": ["Omar Ruiz | 2185"]}
)
assert record.owner.employee_id == 1042
assert record.watchers[0].name == "Omar Ruiz"
```

## Multiple patterns and chaining

Use [parser chains](chaining.md) to accept several formats on one field.

## Optional fields

An [optional placeholder](format-syntax.md#optional-fields) can omit a key. Give the corresponding Pydantic field a default.

## Strict validation

A scanner sends quantities as digits. Convert them during extraction for strict integer validation.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format


class OrderLine(BaseModel):
    sku: str
    quantity: int


StrictOrderLine = Annotated[OrderLine, Format("{sku} | {quantity:d}")]
assert TypeAdapter(StrictOrderLine).validate_python("MUG-BLU | 12", strict=True).quantity == 12
```

With `strict=True` a plain `{quantity}` yields a string that fails integer validation. The `:d` specifier supplies an integer before validation. Strictness and validator context propagate through nested models.

## Next steps

[Combine multiple formats](chaining.md) or [validate an API request](fastapi-integration.md).
