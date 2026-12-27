"""Typed recovery for validation and extraction failures."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Annotated, Any, Generic, TypeVar

from pydantic import AliasChoices, AliasPath, BaseModel, PlainSerializer, ValidationError

from stringent.errors import StringentError

T = TypeVar("T")
Model = TypeVar("Model", bound=BaseModel)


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


def _input_key(data: Any, alias: str | AliasPath | AliasChoices) -> str | None:
    """Find the first supplied validation alias, following Pydantic's choice order."""
    for choice in alias.choices if isinstance(alias, AliasChoices) else [alias]:
        path = choice.path if isinstance(choice, AliasPath) else [choice]
        value = data
        try:
            for part in path:
                if isinstance(value, str):
                    break
                value = value[part]
            else:
                return str(path[0])
        except (KeyError, IndexError, TypeError):
            continue
    return None


def recover_validation_error(
    cls: type[Model], data: Any, exc: ValidationError
) -> ParseResult[Model]:
    """Retain only supplied fields. Ignore unrecognized keys and remove failed inputs."""
    partial: dict[str, Any] = {}
    keys: dict[str, str] = {}
    config = cls.model_config
    if isinstance(data, Mapping):
        by_name = config.get("validate_by_name", config.get("populate_by_name", False))
        by_alias = config.get("validate_by_alias", True)
        for name, field in cls.model_fields.items():
            alias = field.validation_alias
            key = _input_key(data, alias) if alias is not None and by_alias else None
            if key is None:
                if alias is not None and by_alias and not by_name:
                    continue
                key = name
            keys[name] = key
            if key in data:
                partial[key] = data[key]
        if cls.model_config.get("extra") == "allow":
            partial.update((k, v) for k, v in data.items() if isinstance(k, str))

    errors = []
    for error in exc.errors():
        loc = error["loc"]
        errors.append(
            ParseError(".".join(map(str, loc)), error["msg"], error["type"], error.get("input"))
        )
        if not loc:
            partial.clear()
            continue
        # Only errors on the input key itself bypass field-to-alias resolution.
        top_level = len(loc) == 1
        if (top_level and error["type"] == "invalid_key") or not isinstance(loc[0], str):
            continue
        key = loc[0]
        if config.get("loc_by_alias") is False and not (
            top_level and error["type"] == "extra_forbidden"
        ):
            key = keys.get(key, key)
        partial.pop(key, None)
    return ParseResult(None, partial, tuple(errors))
