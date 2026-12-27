# FastAPI integration

Follow the [0.4.0 installation instructions](getting-started.md#installation) first, then install FastAPI and the HTTP client used by `TestClient`. No custom request decoder is required.

```bash
python -m pip install "fastapi>=0.169.0" "httpx2>=2"
```

## Accept mixed input

FastAPI decodes the request body. An order line can be a delimited string or an object. Only the string needs a pattern. Use [JSON composition](json-parsing.md#mixed-format-records) if individual lines can also be JSON-encoded strings.

```python
from typing import Annotated

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, PositiveInt
from stringent import Format


class OrderLine(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: PositiveInt


class Order(BaseModel):
    lines: list[Annotated[OrderLine, Format("{sku} | {quantity}")]]


app = FastAPI()


@app.post("/orders/validate", response_model=Order)
def validate_order(order: Order) -> Order:
    return order


payload = {"lines": ["MUG-BLU | 12", {"sku": "TEA-EARL", "quantity": 6}]}
client = TestClient(app)
response = client.post("/orders/validate", json=payload)
assert response.status_code == 200
print(response.status_code, response.json()["lines"])
```

**Output:**
```
200 [{'sku': 'MUG-BLU', 'quantity': 12}, {'sku': 'TEA-EARL', 'quantity': 6}]
```

## Inspect the contract

**Continue with `app` from Accept mixed input.**

```python
schemas = app.openapi()["components"]["schemas"]
inputs = schemas["Order-Input"]["properties"]["lines"]["items"]
outputs = schemas["Order-Output"]["properties"]["lines"]["items"]
assert {"type": "string"} in inputs["anyOf"]
assert "anyOf" not in outputs
```

The request accepts strings and objects. Responses serialize validated lines as objects. Component names depend on FastAPI's input and output schema settings. The example uses separate input and output schemas, the default in FastAPI 0.169.0.

## Report nested failures

**Continue with `client` from Accept mixed input.**

```python
invalid = client.post("/orders/validate", json={"lines": ["MUG-BLU | 12", "TEA-EARL | 0"]})
assert invalid.status_code == 422
issue = invalid.json()["detail"][0]
print(invalid.status_code, issue["loc"], issue["type"])
```

**Output:**
```
422 ['body', 'lines', 1, 'quantity'] greater_than
```

FastAPI prefixes the Pydantic location with `body`. The index `1` identifies the second order line, where the supplier sent zero units. For complex optional layouts, decide how to report `ParseLimitError` in an application exception handler. See [error handling](error-handling.md#failure-matrix).
