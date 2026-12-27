# Advanced patterns

## Custom parsers

Subclass `Parser` and implement `_parse(self, value: str)`. The hook receives a string. Return a dictionary on success. Raise `ParseMismatch` only when another parser should be tried.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format, ParseMismatch, Parser


class Tagged(Parser):
    def _parse(self, value: str) -> dict[str, str]:
        if not value.startswith("@"):
            raise ParseMismatch("Expected a leading @")
        return {"name": value[1:]}


class Account(BaseModel):
    name: str


assert Tagged().parse("@ada") == {"name": "ada"}
Handle = Annotated[Account, Tagged() | Format("user={name}")]
adapter = TypeAdapter(Handle)
assert adapter.validate_python("@ada") == adapter.validate_python("user=ada")
```

Call `parse()` for direct extraction. This final method rejects non-string inputs with `TypeError` and checks that the hook returned a dictionary. Defining a subclass that overrides `parse()` raises `ParseConfigError`. Use the same parser in chains, model configuration and `Annotated` metadata. During Pydantic validation, structured inputs bypass extraction.

To integrate an external library, call it inside `_parse()`. Translate a recognized but unconvertible input to `ParseConversionError` and a broken parser definition to `ParseConfigError`. Configuration errors propagate through validation, recovery and unions. See [error handling](error-handling.md).

## Inheritance

**Continue with `Tagged` from Custom parsers.**

```python
from typing import ClassVar
from stringent import Json, ParsableModel, Parser


class Member(ParsableModel):
    parser: ClassVar[Parser | None] = Tagged()
    name: str


class Admin(Member):
    role: str = "admin"


class External(Member):
    parser = Json()


assert Admin.model_validate("@ada").role == "admin"
assert External.model_validate('{"name":"ada"}').name == "ada"
```

The explicit `ClassVar[Parser | None]` annotation lets type checkers accept different parser types in subclasses. A subclass can replace the inherited parser or set it to `None`. A field-level parser processes string input before the target model. To accept multiple formats on that field, include each one explicitly in its chain.

## Union types

**Continue with `Admin` and `External` from Inheritance and `BaseModel` from Custom parsers.**

```python
class Event(BaseModel):
    actor: Admin | External


assert isinstance(Event.model_validate({"actor": "@ada"}).actor, Admin)
assert isinstance(Event.model_validate({"actor": '{"name":"ada"}'}).actor, External)
```

Pydantic selects union branches using its own validation rules. A union may try another type after validation fails. Use a single chain on one target type when you need ordered extraction followed by one validation step. A `ParseLimitError` stops both chain and union fallback.

## Next steps

Review [best practices](user-guides/best-practices.md) and [troubleshooting](user-guides/troubleshooting.md).
