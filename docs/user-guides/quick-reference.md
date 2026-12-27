# Quick reference

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format, Json, ParsableModel, Regex


class Point(BaseModel):
    x: int
    y: int


pair = Format("{x:d},{y:d}")
assert pair.parse("1,2") == {"x": 1, "y": 2}
assert Regex("x=(?P<x>[0-9]+)").parse("x=4") == {"x": "4"}

ParsedPoint = Annotated[Point, Json() | pair]
assert TypeAdapter(list[ParsedPoint]).validate_python(["1,2"])[0].x == 1


class Range(ParsableModel):
    parser = Format("{start}:{end}")
    start: int
    end: int


assert Range.model_validate("1:3").end == 3
assert Range.try_validate("1:bad").partial == {"start": "1"}
assert Range.try_validate({"start": 1, "end": 3}).unwrap().start == 1
```

See the [API reference](../api-reference.md) for exception types and all available options.
