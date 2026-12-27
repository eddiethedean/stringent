"""Immutable validation results and diagnostics."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Annotated, Any, Generic, TypeVar

from pydantic import PlainSerializer

from stringent.errors import StringentError

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class ParseError:
    """A diagnostic with a dotted field path. An empty path denotes the whole input."""

    field: str
    error: str
    type: str
    input: object


@dataclass(frozen=True, slots=True)
class ParseResult(Generic[T]):
    """A validated value on success or diagnostics and unaffected raw fields on failure."""

    value: T | None
    partial: Annotated[
        Mapping[str, Any], PlainSerializer(lambda values: dict(values), return_type=dict[str, Any])
    ]
    errors: tuple[ParseError, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "errors", tuple(self.errors))
        if (self.value is None) != bool(self.errors):
            raise ValueError("A result requires either a non-None value or errors")
        if self.partial and not self.errors:
            raise ValueError("A successful result cannot contain partial data")
        object.__setattr__(self, "partial", MappingProxyType(dict(self.partial)))

    def __reduce__(self) -> tuple[type, tuple[Any, ...]]:
        # Mapping proxies cannot be copied directly. Rebuild through __post_init__
        # so copies and deserialized results retain the read-only mapping.
        return type(self), (self.value, dict(self.partial), self.errors)

    def __bool__(self) -> bool:
        raise TypeError("Check result.ok explicitly to determine validation success")

    @property
    def ok(self) -> bool:
        """Whether validation succeeded."""
        return not self.errors

    def unwrap(self) -> T:
        """Return the validated value or raise StringentError with the first diagnostic."""
        if self.errors:
            raise StringentError(self.errors[0].error)
        if self.value is None:
            raise StringentError("No validated value")
        return self.value
