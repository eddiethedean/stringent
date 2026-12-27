# Advanced patterns

## Custom parsers

Subclass `Parser` and implement `_parse(self, value: str)`. The hook receives a string. Extract the fields here and keep domain validation on the Pydantic model. Return a dictionary on success. Raise `ParseMismatch` only when another parser should be tried.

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

Call `parse()` for direct extraction. This final method rejects non-string inputs with `TypeError` and checks that the hook returned a dictionary. Defining a subclass that overrides `parse()` raises `ParseConfigError`. Use the same parser in chains and `Annotated` metadata. During Pydantic validation, structured inputs bypass extraction.

To integrate an external library, call it inside `_parse()`. Translate a recognized but unconvertible input to `ParseConversionError` and a broken parser definition to `ParseConfigError`. Configuration errors propagate through validation, including unions. See [error handling](error-handling.md).

## Union types

When models share a format, put one parser around the union, as in `Annotated[Short | Full, Format("{id:d}|{name}")]`. Pydantic can then compare every captured field before choosing a model. This matters for overlapping branches with dates or custom validators. Separate Python validation of a JSON string can hide the field count from the outer union and favor the first matching branch.

For distinct formats, attach a parser to each branch. Pydantic’s `Tag` gives the branch a short name in validation errors. The tag belongs after the parser in the annotation.

```python
from typing import Annotated
from pydantic import BaseModel, Tag, ValidationError
from stringent import Format


class External(BaseModel):
    name: str


class Local(BaseModel):
    name: str


LocalInput = Annotated[Local, Format("@{name}"), Tag("local")]
ExternalInput = Annotated[External, Format("external={name}"), Tag("external")]


class Event(BaseModel):
    actor: LocalInput | ExternalInput


assert isinstance(Event.model_validate({"actor": "@ada"}).actor, Local)
assert isinstance(Event.model_validate({"actor": "external=ada"}).actor, External)
try:
    Event.model_validate({"actor": "?"})
except ValidationError as exc:
    assert [e["loc"] for e in exc.errors()] == [("actor", "local"), ("actor", "external")]
else:
    raise AssertionError("Expected both branches to reject the input")
```

Pydantic selects union branches using its own validation rules. A union may try another type after validation fails. Use a single chain on one target type when you need ordered extraction followed by one validation step. A `ParseLimitError` stops both chain and union fallback.

## Next steps

Review [best practices](user-guides/best-practices.md) and [troubleshooting](user-guides/troubleshooting.md).
