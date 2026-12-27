from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Any
from unittest.mock import patch

import formatparse
import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from stringent import Format
from stringent._cache import compile_format, compile_variation
from stringent._optional import _plan


@pytest.fixture(autouse=True)
def cold_caches() -> Iterator[None]:
    caches = (compile_format, compile_variation, _plan)
    for cache in caches:
        cache.cache_clear()
    yield
    for cache in caches:
        cache.cache_clear()


def test_model_pattern_reuse_after_validation_failure() -> None:
    class Entry(BaseModel):
        number: int

    entry_adapter = TypeAdapter(Annotated[Entry, Format("row={number}")])

    with patch.object(formatparse, "compile", wraps=formatparse.compile) as compile_pattern:
        assert entry_adapter.validate_python("row=1").model_dump() == {"number": 1}
        assert entry_adapter.validate_python("row=2").model_dump() == {"number": 2}
        with pytest.raises(ValidationError):
            entry_adapter.validate_python("row=bad")
        assert entry_adapter.validate_python("row=3") == Entry(number=3)
        assert compile_pattern.call_count == 0


def test_optional_layout_reuse() -> None:
    fields = [f"{{extra{i}?}}" for i in range(20)]
    with patch.object(formatparse, "compile", wraps=formatparse.compile) as compile_pattern:
        pattern = Format(",".join(["{start}", *fields, "{end}"]))
        assert pattern.parse("a,b") == {"start": "a", "end": "b"}
        assert pattern.parse("c,d") == {"start": "c", "end": "d"}
        # Only the original pattern and the matching fallback need compilation.
        assert compile_pattern.call_count == 2


def test_concurrent_construction_and_reuse() -> None:
    def parse(i: int) -> dict[str, Any]:
        return Format("item:{number:d},{extra?}").parse(f"item:{i}")

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(parse, range(100))) == [{"number": i} for i in range(100)]
    # lru_cache permits concurrent misses on the same cold key.
    for cache in (compile_format, compile_variation):
        info = cache.cache_info()
        assert info.currsize == 1
        assert info.hits > 0
        assert info.misses + info.hits == 100


@pytest.mark.parametrize("variation", [True, False])
def test_independent_lru_bounds(variation: bool) -> None:
    cache, other, capacity = (
        (compile_variation, compile_format, 256)
        if variation
        else (compile_format, compile_variation, 128)
    )
    hot = cache("hot={value}")
    cold = cache("cold={value}")
    protected = other("cold={value}")
    for i in range(capacity - 2):
        cache(f"{i}={{value}}")
    assert cache.cache_info().currsize == capacity
    assert cache("hot={value}") is hot
    cache("overflow={value}")
    assert cache.cache_info().currsize == capacity
    assert cache("hot={value}") is hot
    assert cache("cold={value}") is not cold
    assert other("cold={value}") is protected
    assert other.cache_info().currsize == 1


def test_optional_plan_is_bounded_and_independent_of_input() -> None:
    pattern = Format("{first},{second?}")
    for i in range(150):
        assert pattern.parse(str(i)) == {"first": str(i)}
    assert _plan.cache_info().currsize == 1
    first = _plan(pattern.pattern)
    for i in range(128):
        _plan(f"{i}={{value?}}")
    assert _plan.cache_info().currsize == 128
    assert _plan(pattern.pattern) is not first
