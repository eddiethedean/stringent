from pydantic import EmailStr

from stringent import Format, Json, ParsableModel


def test_union_type_with_parser() -> None:
    """Test union types with parser."""

    class Info(ParsableModel):
        name: str
        age: int
        city: str

    class PipeInfo(Info):
        parser = Format("{name} | {age} | {city}")

    class SpaceInfo(Info):
        parser = Format("{name} {age} {city}")

    class Record(ParsableModel):
        id: int
        info: PipeInfo | SpaceInfo
        email: EmailStr

    # Test pipe-separated parsing
    data1 = {
        "id": 1,
        "info": "Alice | 30 | NYC",
        "email": "alice@example.com",
    }
    record1 = Record(**data1)  # type: ignore[arg-type]
    assert isinstance(record1.info, PipeInfo)
    assert record1.info.name == "Alice"
    assert record1.info.age == 30
    assert record1.info.city == "NYC"

    # Test space-separated parsing
    data2 = {
        "id": 2,
        "info": "Bob 25 Chicago",
        "email": "bob@example.com",
    }
    record2 = Record(**data2)  # type: ignore[arg-type]
    assert isinstance(record2.info, SpaceInfo)
    assert record2.info.name == "Bob"
    assert record2.info.age == 25
    assert record2.info.city == "Chicago"


def test_union_type_with_json_flag() -> None:
    """Test union types with Json()."""

    class Info(ParsableModel):
        name: str
        age: int
        city: str

    class JsonInfo(Info):
        parser = Json()

    class PipeInfo(Info):
        parser = Format("{name} | {age} | {city}")

    class Record(ParsableModel):
        id: int
        info: JsonInfo | PipeInfo
        email: EmailStr

    # Test JSON parsing
    data = {
        "id": 1,
        "info": '{"name": "Joe", "age": 55, "city": "Tampa"}',
        "email": "joe@example.com",
    }
    record = Record(**data)  # type: ignore[arg-type]
    assert isinstance(record.info, JsonInfo)
    assert record.info.name == "Joe"
    assert record.info.age == 55
    assert record.info.city == "Tampa"


def test_union_type_with_parser_chain() -> None:
    """Test class with both Json() and parser."""

    class Info(ParsableModel):
        name: str
        age: int
        city: str

    class FlexibleInfo(Info):
        parser = Json() | Format("{name} | {age} | {city}")

    class Record(ParsableModel):
        id: int
        info: FlexibleInfo
        email: EmailStr

    # Test JSON parsing (should be tried first)
    data1 = {
        "id": 1,
        "info": '{"name": "Alice", "age": 30, "city": "NYC"}',
        "email": "alice@example.com",
    }
    record1 = Record(**data1)  # type: ignore[arg-type]
    assert record1.info.name == "Alice"
    assert record1.info.age == 30
    assert record1.info.city == "NYC"

    # Test pattern parsing (fallback when JSON fails)
    data2 = {
        "id": 2,
        "info": "Bob | 25 | Chicago",
        "email": "bob@example.com",
    }
    record2 = Record(**data2)  # type: ignore[arg-type]
    assert record2.info.name == "Bob"
    assert record2.info.age == 25
    assert record2.info.city == "Chicago"


def test_union_type_parsing_order() -> None:
    """Test that union types are tried in order."""

    class Info(ParsableModel):
        name: str
        age: int
        city: str

    class FirstInfo(Info):
        parser = Format("{name} | {age} | {city}")

    class SecondInfo(Info):
        parser = Format("{name} {age} {city}")

    class Record(ParsableModel):
        id: int
        info: FirstInfo | SecondInfo
        email: EmailStr

    # This string matches FirstInfo pattern, so it should use FirstInfo
    data = {
        "id": 1,
        "info": "Alice | 30 | NYC",
        "email": "alice@example.com",
    }
    record = Record(**data)  # type: ignore[arg-type]
    assert isinstance(record.info, FirstInfo)
    assert record.info.name == "Alice"


def test_union_type_fallback_behavior() -> None:
    """Test fallback when first type fails."""

    class Info(ParsableModel):
        name: str
        age: int
        city: str

    class PipeInfo(Info):
        parser = Format("{name} | {age} | {city}")

    class SpaceInfo(Info):
        parser = Format("{name} {age} {city}")

    class Record(ParsableModel):
        id: int
        info: PipeInfo | SpaceInfo
        email: EmailStr

    # This string doesn't match PipeInfo pattern, so should fall back to SpaceInfo
    data = {
        "id": 1,
        "info": "Eve 35 Dallas",
        "email": "eve@example.com",
    }
    record = Record(**data)  # type: ignore[arg-type]
    assert isinstance(record.info, SpaceInfo)
    assert record.info.name == "Eve"
    assert record.info.age == 35
    assert record.info.city == "Dallas"


def test_union_type_with_dict_input() -> None:
    """Test that dict inputs still work (no parsing needed)."""

    class Info(ParsableModel):
        name: str
        age: int
        city: str

    class PipeInfo(Info):
        parser = Format("{name} | {age} | {city}")

    class JsonInfo(Info):
        parser = Json()

    class Record(ParsableModel):
        id: int
        info: JsonInfo | PipeInfo
        email: EmailStr

    # Dict input should work without parsing
    data = {
        "id": 1,
        "info": {"name": "Alice", "age": 30, "city": "NYC"},
        "email": "alice@example.com",
    }
    record = Record(**data)  # type: ignore[arg-type]
    assert record.info.name == "Alice"
    assert record.info.age == 30
    assert record.info.city == "NYC"


def test_json_parsable_model_with_union_types() -> None:
    """Test that ParsableModel works with union types."""

    class JsonUser(ParsableModel):
        parser = Json()
        name: str
        age: int

    class PatternUser(ParsableModel):
        parser = Format("{name} | {age}")
        name: str
        age: int

    class Record(ParsableModel):
        id: int
        user: JsonUser | PatternUser

    # Test with JSON string (should use JsonUser)
    data = {"id": 1, "user": '{"name": "Alice", "age": 30}'}
    record = Record(**data)  # type: ignore[arg-type]
    assert isinstance(record.user, JsonUser)
    assert record.user.name == "Alice"
    assert record.user.age == 30

    # Test with pattern string (should use PatternUser)
    data2 = {"id": 2, "user": "Bob | 25"}
    record2 = Record(**data2)  # type: ignore[arg-type]
    assert isinstance(record2.user, PatternUser)
    assert record2.user.name == "Bob"
    assert record2.user.age == 25
