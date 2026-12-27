# Practical recipes

Each example runs independently after [installation](getting-started.md#installation).

## Parse a log line

Find requests slower than 500 ms. This gateway writes a dash when the upstream duration is missing. Keep those lines for inspection.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from stringent import Regex


class Request(BaseModel):
    path: str
    status: int = Field(ge=100, le=599)
    elapsed_ms: int = Field(ge=0)


access = Regex(r"GET (?P<path>\S+) (?P<status>\d{3}) (?P<elapsed_ms>\d+)ms")
logs = TypeAdapter(Annotated[Request, access])
for line in ["GET /health 200 8ms", "GET /catalog/tea 200 842ms", "GET /checkout 504 -"]:
    try:
        request = logs.validate_python(line)
    except ValidationError as exc:
        print(exc.errors()[0]["type"], line)
    else:
        if request.elapsed_ms > 500:
            print(request.status, request.path, request.elapsed_ms, "ms")
```

**Output:**
```
200 /catalog/tea 842 ms
parse_mismatch GET /checkout 504 -
```

## Accept legacy text in an API request

A checkout endpoint accepts a product code and quantity from either a barcode scanner or a mobile app. Both inputs serialize to the same order line. See [FastAPI integration](fastapi-integration.md) for HTTP error handling.

```python
from typing import Annotated
from pydantic import BaseModel, Field, PositiveInt, ValidationError
from stringent import Format


class Item(BaseModel):
    sku: str = Field(pattern=r"^[A-Z0-9]+-[A-Z0-9]+$")
    quantity: PositiveInt


class Order(BaseModel):
    item: Annotated[Item, Format("{sku} x{quantity}")]


for body in [
    '{"item":"MUG-BLU x2"}',
    '{"item":{"sku":"MUG-BLU","quantity":2}}',
    '{"item":"MUG-BLU x0"}',
]:
    try:
        print(Order.model_validate_json(body).model_dump_json())
    except ValidationError as exc:
        print(exc.errors()[0]["loc"])
```

**Output:**
```
{"item":{"sku":"MUG-BLU","quantity":2}}
{"item":{"sku":"MUG-BLU","quantity":2}}
('item', 'quantity')
```

## Read an environment setting

Read a host and port from one variable. The example uses a sample environment mapping. In an application, pass `os.environ["REDIS_ENDPOINT"]` to the adapter. The model requires a nonempty host without whitespace and checks the port range.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from stringent import Format


class CacheEndpoint(BaseModel):
    host: str = Field(pattern=r"^\S+$")
    port: int = Field(ge=1, le=65535)


servers = TypeAdapter(Annotated[CacheEndpoint, Format("{host}:{port}")])
for env in [{"REDIS_ENDPOINT": "cache.internal:6379"}, {"REDIS_ENDPOINT": "cache.internal:66379"}]:
    try:
        endpoint = servers.validate_python(env["REDIS_ENDPOINT"])
        print(endpoint.host, endpoint.port)
    except ValidationError as exc:
        print(env["REDIS_ENDPOINT"], exc.errors()[0]["msg"])
```

**Output:**
```
cache.internal 6379
cache.internal:66379 Input should be less than or equal to 65535
```

## Keep valid rows in a batch

A greenhouse exports relative humidity as a percentage. Keep usable readings and flag impossible values with their line numbers.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from stringent import Format


class Reading(BaseModel):
    sensor: str
    humidity: float = Field(ge=0, le=100)


readings = TypeAdapter(Annotated[Reading, Format("{sensor}={humidity}%")])
accepted = []
for number, row in enumerate(["north-01=63.5%", "south-02=154%", "roof-01=48%"], start=1):
    try:
        accepted.append(readings.validate_python(row))
    except ValidationError as exc:
        print("Line", number, row, exc.errors()[0]["msg"])
print([r.sensor for r in accepted])
```

**Output:**
```
Line 2 south-02=154% Input should be less than or equal to 100
['north-01', 'roof-01']
```

## Parse nested records

A fleet tracking feed sends a van ID followed by GPS coordinates. Validate latitude and longitude independently so dispatch can flag an out-of-range latitude when the coordinates arrive in reverse order.

```python
from typing import Annotated
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from stringent import Format


class Point(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Pin(BaseModel):
    vehicle: str
    point: Annotated[Point, Format("{latitude},{longitude}")]


pins = TypeAdapter(Annotated[Pin, Format("{vehicle}@{point}")])
for record in ["VAN-14@47.61,-122.33", "VAN-22@-122.33,47.61"]:
    try:
        pin = pins.validate_python(record)
        print(pin.vehicle, pin.point.latitude, pin.point.longitude)
    except ValidationError as exc:
        print(exc.errors()[0]["loc"])
```

**Output:**
```
VAN-14 47.61 -122.33
('point', 'latitude')
```

## Share a parsed type across models

Use the same depot codes on outbound shipments and return pickups. Report incomplete codes at the field where they arrived.

```python
from typing import Annotated
from pydantic import BaseModel, Field, ValidationError
from stringent import Format


class Depot(BaseModel):
    airport: str = Field(pattern=r"^[A-Z]{3}$")
    bay: int = Field(ge=1, le=40)


DepotCode = Annotated[Depot, Format("{airport}-{bay}")]


class Delivery(BaseModel):
    ship_to: DepotCode


class Return(BaseModel):
    pickup: DepotCode


depot = Delivery.model_validate({"ship_to": "SEA-12"}).ship_to
assert Return.model_validate({"pickup": "SEA-12"}).pickup == depot
print(depot.airport, "bay", depot.bay)
try:
    Return.model_validate({"pickup": "SEA"})
except ValidationError as exc:
    print(exc.errors()[0]["loc"])
```

**Output:**
```
SEA bay 12
('pickup',)
```

See the [quick reference](user-guides/quick-reference.md) for more expressions and the [failure matrix](error-handling.md#failure-matrix) for exception types.
