# FastAPI integration

Follow the [0.4.0 installation instructions](getting-started.md#installation) first, then install FastAPI and the HTTP client used by `TestClient`. No custom request decoder is required.

```bash
python -m pip install "fastapi>=0.169.0" "httpx2>=2"
```

## Accept mixed input

FastAPI decodes the request body. A member can be a delimited string or an object. Only the string needs a pattern. Use [JSON composition](json-parsing.md#mixed-format-records) if individual members can also be JSON-encoded strings.

```python
from typing import Annotated

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from stringent import Format


class Person(BaseModel):
    name: str
    age: int


class Team(BaseModel):
    members: list[Annotated[Person, Format("{name} | {age}")]]


app = FastAPI()


@app.post("/teams", response_model=Team)
def create_team(team: Team) -> Team:
    return team


payload = {"members": ["Alice | 30", {"name": "Bob", "age": 25}]}
client = TestClient(app)
response = client.post("/teams", json=payload)
assert response.status_code == 200
print(response.status_code, response.json()["members"])
```

**Output:**
```
200 [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 25}]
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

The request accepts strings and objects. Responses serialize validated members as objects. Component names depend on FastAPI's input and output schema settings. The example uses separate input and output schemas, the default in FastAPI 0.169.0.

## Report nested failures

**Continue with `client` from Accept mixed input.**

```python
invalid = client.post("/teams", json={"members": ["Alice | unknown"]})
assert invalid.status_code == 422
issue = invalid.json()["detail"][0]
print(invalid.status_code, issue["loc"], issue["type"])
```

**Output:**
```
422 ['body', 'members', 0, 'age'] int_parsing
```

FastAPI prefixes the Pydantic location with `body`. The index `0` identifies the first member. For complex optional layouts, decide how to report `ParseLimitError` in an application exception handler. See [error handling](error-handling.md#failure-matrix).
