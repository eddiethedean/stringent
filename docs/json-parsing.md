# JSON parsing

`Json()` accepts a JSON object and returns its dictionary. Arrays, primitives and malformed JSON raise `ParseMismatch`. A chain may then try another parser. Unquoted `NaN`, `Infinity` and `-Infinity` are invalid JSON. Quoted versions remain ordinary strings.

```python
from stringent import Format, Json, ParsableModel


class User(ParsableModel):
    parser = Json() | Format("{name} | {age}")
    name: str
    age: int


user = User.model_validate('{"name":"Alice","age":30}')
assert user == User.model_validate("Alice | 30")
assert user == User.model_validate_json('{"name":"Alice","age":30}')
```

Use Pydantic's `model_validate_json` when the transport always provides a JSON document. Use `Json()` for strings that contain JSON objects, including strings embedded in an already decoded document.

## Nested JSON strings

**Continue with `User` and `user` from the first example.**

```python
from pydantic import BaseModel


class Envelope(BaseModel):
    user: User


assert Envelope.model_validate({"user": '{"name":"Alice","age":30}'}).user == user
assert Envelope.model_validate({"user": user.model_dump()}).user == user
```

## Invalid fields

**Continue with `User` from the first example.**

```python
result = User.try_validate('{"name":"Alice","age":[]}')
assert not result.ok
assert result.partial == {"name": "Alice"}
assert result.errors[0].field == "age"
```

Once an object has been decoded, a field validation error ends processing for that chain. Put `Json()` before generic format patterns to preserve JSON value types.

## Next steps

[Handle nested failures](error-handling.md) or [accept mixed requests in FastAPI](fastapi-integration.md).
