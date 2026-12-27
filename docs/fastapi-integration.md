# FastAPI integration

Follow the [0.4.0 installation instructions](getting-started.md#installation) first, then install FastAPI. No custom request decoder is required.

```bash
python -m pip install fastapi
```

## Accept mixed input

```python
from typing import Annotated

from fastapi import FastAPI
from pydantic import BaseModel
from stringent import Format, Json


class Person(BaseModel):
    name: str
    age: int


class Team(BaseModel):
    members: list[Annotated[Person, Json() | Format("{name} | {age}")]]


app = FastAPI()


@app.post("/teams", response_model=Team)
def create_team(team: Team) -> Team:
    return team


payload = {"members": ["Alice | 30", {"name": "Bob", "age": 25}]}
response = create_team(Team.model_validate(payload))
assert response.model_dump()["members"][0] == {"name": "Alice", "age": 30}
```

## Inspect the contract

**Continue with `app` from Accept mixed input.**

```python
schemas = app.openapi()["components"]["schemas"]
inputs = schemas["Team-Input"]["properties"]["members"]["items"]
outputs = schemas["Team-Output"]["properties"]["members"]["items"]
assert {"type": "string"} in inputs["anyOf"]
assert "anyOf" not in outputs
```

The request accepts strings and objects. Responses serialize validated members as objects. Component names depend on FastAPI's input and output schema settings. The example uses the project's locked FastAPI version.

## Report nested failures

**Continue with `Team` from Accept mixed input.**

```python
from pydantic import ValidationError

try:
    Team.model_validate({"members": ["Alice | unknown"]})
except ValidationError as exc:
    assert exc.errors()[0]["loc"] == ("members", 0, "age")
else:
    raise AssertionError("Expected an invalid age")
```

FastAPI handles ordinary Pydantic request validation errors. If your application accepts complex optional layouts, decide how to report `ParseLimitError` in an application exception handler.
