# Quick reference

```python
from typing import Annotated
from pydantic import BaseModel, TypeAdapter
from stringent import Format, Regex


class Point(BaseModel):
    x: int
    y: int


pair = Format("{x:d},{y:d}")
assert pair.parse("1,2") == {"x": 1, "y": 2}
assert Regex("x=(?P<x>[0-9]+)").parse("x=4") == {"x": "4"}

ParsedPoint = Annotated[Point, pair]
assert TypeAdapter(list[ParsedPoint]).validate_python(["1,2"])[0].x == 1


class Range(BaseModel):
    start: int
    end: int


ParsedRange = Annotated[Range, Format("{start}:{end}")]
range_adapter = TypeAdapter(ParsedRange)

assert range_adapter.validate_python("1:3").end == 3
assert range_adapter.validate_python({"start": 1, "end": 3}).start == 1
```

For [JSON input](../json-parsing.md), use `model_validate_json` for documents, `pydantic.Json[T]` for encoded fields and `stringent.Json() | pair` for mixed strings.

See the [API reference](../api-reference.md) for exception types and all available options.
