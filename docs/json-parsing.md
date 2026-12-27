# JSON with Pydantic

Choose the API based on where the JSON appears.

| Input | Use |
| --- | --- |
| A complete document | `Model.model_validate_json(raw)` |
| A JSON array of records | `TypeAdapter(list[Model]).validate_json(raw)` |
| One field containing encoded JSON | `pydantic.Json[Model]` |
| A string that could be a JSON object or a text record | `stringent.Json() \| Format(pattern)` |

## Complete documents

Pydantic decodes the document and validates each field. A pattern can still handle text inside it.

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format


class User(BaseModel):
    name: str
    age: int


ParsedUser = Annotated[User, Format("{name} | {age}")]

user = User.model_validate_json('{"name":"Ada","age":31}')
rows = TypeAdapter(list[ParsedUser]).validate_json('["Ada | 31", {"name":"Ada","age":31}]')
assert rows == [user, user]
```

## Encoded fields

Use Pydantic’s `Json[T]` when one field always contains a JSON string. Pydantic decodes it and validates the result as `T`. For an already decoded object, declare the field as `T`.

**Continue with `User` and `user` from Complete documents.**

```python
import pydantic


class Envelope(pydantic.BaseModel):
    user: pydantic.Json[User]


envelope = Envelope.model_validate({"user": '{"name":"Ada","age":31}'})
assert envelope.user == user
```

## Mixed-format records

Use Stringent’s `Json()` when an encoded object is one of several possible text formats. Put it before a pattern that could capture the entire object as text.

```python
from typing import Annotated

from pydantic import BaseModel, TypeAdapter, ValidationError
from stringent import Format, Json


class Member(BaseModel):
    name: str
    age: int = 0


MixedMember = Annotated[Member, Json() | Format("{name}")]
adapter = TypeAdapter(MixedMember)
assert adapter.validate_python("Ada").age == 0
assert adapter.validate_python('{"name":"Ada","age":31}').age == 31
assert adapter.validate_python({"name": "Ada", "age": 31}).age == 31

try:
    adapter.validate_python('{"name":"Ada","age":"invalid"}')
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("age",)
else:
    raise AssertionError("Invalid age must stop the chain")
```

Once `Json()` extracts the object, the chain stops. A Pydantic union may try another branch after a validation failure. Use a [parser chain](chaining.md) when a successful extraction must determine the format.

## Strict validation

Pydantic accepts ISO date strings in structured JSON with `strict=True`. A parser returns a Python dictionary, where a strict date field requires a Python date. Typed captures and custom objects retain their Python types. When a record has custom validators, validators inside the parser annotation see `info.mode == "python"`. Structured JSON objects keep JSON mode. If a before-validator supplies Python objects such as dates or existing models, Stringent passes those objects through without serializing them.

**Continue with `BaseModel`, `ValidationError` and `Json` from Mixed-format records.**

```python
from datetime import date


class Event(BaseModel):
    day: date


raw = '{"day":"2025-01-01"}'
assert Event.model_validate_json(raw, strict=True).day == date(2025, 1, 1)
try:
    Event.model_validate(Json().parse(raw), strict=True)
except ValidationError as exc:
    assert exc.errors()[0]["type"] == "date_type"
else:
    raise AssertionError("Expected a Python date")
```

## Validation options

Set extra-field handling and accepted aliases on the **record model** when every input must follow the same rules. For example, a request that uses only `extra="forbid"` at the call site can still accept unexpected fields in a text record inside JSON.

| Input reaching the parsed type | `strict` and `context` | Per-call `extra`, `by_alias` and `by_name` |
| --- | --- | --- |
| Text or a dictionary passed to `validate_python` | Preserved | Applied |
| A structured object in a JSON document | Preserved | Applied |
| A text record inside JSON with simple fields such as `int` and `str` | Preserved | Applied |
| A text record that requires separate Python validation, for example with dates, tuples or custom validators | Preserved | The record model’s own settings apply |

Stringent uses Pydantic’s normal validation path for simple fields and their lists and string-keyed dictionaries. Adding a field that needs different Python and JSON rules can change which overrides apply. A mapping field inherits its enclosing model’s configuration on either path.

Pydantic’s `Json[T]` starts a new JSON document even when the outer call uses `validate_python`. Apply the JSON rows of the table to its decoded content. Stringent’s `Json()` is an extractor, so a Python string passed to `validate_python` still uses the first row.

Here, both the structured object and the text record accept the alias `n`. The model rejects unexpected keys in either form.

```python
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from stringent import Format


class Reading(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_by_alias=True, validate_by_name=False)
    number: int = Field(alias="n")


ParsedReading = Annotated[Reading, Format("n={n},{note}") | Format("n={n}")]
readings = TypeAdapter(list[ParsedReading])
assert [r.number for r in readings.validate_json('[{"n":1},"n=2"]')] == [1, 2]

try:
    readings.validate_json('[{"n":1},"n=2,unknown"]')
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == (1, "note")
    assert exc.errors()[0]["type"] == "extra_forbidden"
else:
    raise AssertionError("Unexpected key escaped validation")
```

### Accessing earlier fields

For a JSON string with a custom validator inside the parser annotation, Stringent validates the extracted dictionary in a separate Python call. A validator inside that call cannot see the enclosing field name or earlier fields on the parent through `info.field_name` or `info.data`. Validators on the extracted model still see their own fields. For a check that needs a sibling on the parent, use a field validator on the parent or place `AfterValidator` to the right of the parser.

**Continue with `Reading` and the imports from Validation options.**

```python
from pydantic import AfterValidator, ValidationInfo


def check_limit(reading: Reading, info: ValidationInfo) -> Reading:
    if reading.number > info.data["limit"]:
        raise ValueError("Reading exceeds the limit")
    return reading


class Report(BaseModel):
    limit: int
    reading: Annotated[Reading, Format("n={n}"), AfterValidator(check_limit)]


assert Report.model_validate_json('{"limit":3,"reading":"n=2"}').reading.number == 2
```

## Decoder limits

`stringent.Json()` uses `pydantic_core.from_json` with `allow_inf_nan=False`. It requires a complete object. Arrays, primitives, malformed input and unquoted `NaN`, `Infinity` or `-Infinity` raise `ParseMismatch` and permit fallback. Quoted versions are strings.

Excessive nesting raises `ParseLimitError`. A number that the decoder reports as out of range raises `ParseConversionError`. Both stop fallback. Pydantic controls decoder limits. For finite numeric fields, use Pydantic’s `FiniteFloat` to reject overflow to infinity.

See [error handling](error-handling.md) and [FastAPI integration](fastapi-integration.md).
