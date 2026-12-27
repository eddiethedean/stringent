from typing import Annotated

from pydantic import BaseModel

from stringent import Format
from tests.sample_models import Info


def test_parse_pattern_inheritance() -> None:
    """Test that parse patterns are inherited from parent classes."""

    class BaseRecord(BaseModel):
        info: Annotated[Info, Format("{name} | {age} | {city}")]

    class DerivedRecord(BaseRecord):
        extra: str

    # Test that inherited pattern works
    data = {"info": "Alice | 30 | NYC", "extra": "test"}
    record = DerivedRecord(**data)  # type: ignore[arg-type]
    assert record.info.name == "Alice"
    assert record.info.age == 30
    assert record.info.city == "NYC"
    assert record.extra == "test"


def test_parse_pattern_override() -> None:
    """Test that child classes can override parent parse patterns."""

    class BaseRecord(BaseModel):
        info: Annotated[Info, Format("{name} | {age} | {city}")]

    class DerivedRecord(BaseRecord):
        info: Annotated[Info, Format("{name} {age} {city}")]

    # Test that the overridden pattern works
    data = {"info": "Eve 35 Dallas"}
    record = DerivedRecord(**data)  # type: ignore[arg-type]
    assert record.info.name == "Eve"
    assert record.info.age == 35
    assert record.info.city == "Dallas"
