"""Capture root validation input and recover unaffected raw fields."""

from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, TypeVar

from pydantic import AliasChoices, AliasPath, BaseModel, ValidationError
from pydantic_core import ErrorDetails, core_schema

from stringent.errors import ParseLimitError
from stringent.results import ParseError, ParseResult

Model = TypeVar("Model", bound=BaseModel)
_Path = tuple[str | int, ...]


@dataclass(slots=True)
class _Input:
    data: Any
    # A wrap validator can restore nested containers as soon as its handler
    # returns. Keep the actual selection without deep-copying user objects.
    aliases: dict[str, tuple[_Path, Any]]


@dataclass(slots=True)
class _Capture:
    model: type[BaseModel]
    paths: dict[str, list[_Path]]
    original: _Input | None
    current: _Input

    @property
    def source(self) -> _Input:
        # Keep mapping values from before user validators ran. Text only
        # acquires fields after the root parser has extracted a dictionary.
        return self.original if self.original is not None else self.current


_pending: ContextVar[_Capture | None] = ContextVar("stringent_pending", default=None)
_active: ContextVar[_Capture | None] = ContextVar("stringent_active", default=None)


def recovery_scope(
    model: type[BaseModel], data: Any, handler: core_schema.ValidatorFunctionWrapHandler
) -> Any:
    """Let retries share the root capture and isolate recursive model calls."""
    capture = _pending.get()
    if capture is None and _active.get() is None:
        return handler(data)
    pending = _pending.set(None)
    active = _active.set(capture if capture is not None and capture.model is model else None)
    try:
        return handler(data)
    finally:
        _active.reset(active)
        _pending.reset(pending)


def record_input(value: Any) -> None:
    """Remember the current attempt without changing the user's validation context."""
    capture = _active.get()
    if capture is not None:
        capture.current = _snapshot(capture.paths, value)


def _paths(name: str, alias: str | AliasPath | AliasChoices, by_name: bool) -> list[_Path]:
    """List the accepted validation paths in Pydantic's lookup order."""
    paths: list[_Path]
    if isinstance(alias, AliasChoices):
        paths = [tuple(path) for path in alias.convert_to_aliases()]
    elif isinstance(alias, AliasPath):
        paths = [tuple(alias.path)]
    else:
        paths = [(alias,)]
    if by_name:
        paths.append((name,))
    return paths


_MISSING = object()


def _lookup(data: Any, path: _Path) -> Any:
    try:
        for part in path:
            # Avoid invoking __missing__ on a defaultdict while inspecting it.
            if isinstance(data, str) or (isinstance(data, Mapping) and part not in data):
                return _MISSING
            data = data[part]
    except (KeyError, IndexError, TypeError):
        return _MISSING
    return data


def _alias_paths(model: type[BaseModel]) -> dict[str, list[_Path]]:
    config = model.model_config
    if not config.get("validate_by_alias", True):
        return {}
    by_name = config.get("validate_by_name", config.get("populate_by_name", False))
    return {
        name: _paths(name, field.validation_alias, by_name)
        for name, field in model.model_fields.items()
        if field.validation_alias is not None
    }


def _snapshot(paths: dict[str, list[_Path]], data: Any) -> _Input:
    if not isinstance(data, Mapping):
        return _Input(data, {})
    snapshot = _Input(dict(data), {})
    for name, choices in paths.items():
        for path in choices:
            value = _lookup(snapshot.data, path)
            if value is not _MISSING:
                snapshot.aliases[name] = (path, value)
                break
    return snapshot


def _input_owners(capture: _Capture) -> tuple[dict[str, Any], dict[_Path, set[str]]]:
    """Map diagnostic paths back to the original top-level inputs for each field."""
    model = capture.model
    source = capture.source.data
    current = capture.current.data
    config = model.model_config
    loc_by_alias = config.get("loc_by_alias", True)
    partial: dict[str, Any] = {}
    owners: dict[_Path, set[str]] = {}
    for name in model.model_fields:
        paths = capture.paths.get(name)
        if not paths:
            if name in source:
                partial[name] = source[name]
            continue

        original, _ = capture.source.aliases.get(name, (None, None))
        if original is not None:
            key = str(original[0])
            partial[key] = source[key]
        # A single alias already identifies the input in the diagnostic.
        if loc_by_alias and len(paths) == 1:
            continue

        selected, value = capture.current.aliases.get(name, (None, None))
        # A missing field is reported at the first alias even when a different
        # choice has a supplied parent. loc_by_alias only controls presentation.
        location = (selected or paths[0]) if loc_by_alias else (name,)
        keys = owners.setdefault(location, set())
        if original is not None:
            keys.add(str(original[0]))
        if selected is not None:
            keys.add(str(selected[0]))
            # A validator can move an extra onto an already supplied alias.
            if (
                config.get("extra") == "allow"
                and isinstance(current, Mapping)
                and name in source
                and name not in current
                and source[name] is value
            ):
                keys.add(name)
        else:
            keys.update(str(path[0]) for path in paths)
    if config.get("extra") == "allow":
        partial.update((k, v) for k, v in source.items() if isinstance(k, str))
    return partial, owners


def _matches_input(value: Any, tail: _Path, target: Any) -> bool:
    """Diagnostics may include union labels or point to a missing child's parent."""
    if value is target:
        return True
    # A union label may itself be a key in the input. Keep both interpretations
    # and deduplicate by identity, including for shared or recursive containers.
    parents = {id(value): value}
    for part in tail:
        for parent in tuple(parents.values()):
            child = _lookup(parent, (part,))
            if child is target:
                return True
            if isinstance(child, (Mapping, list, tuple)):
                parents[id(child)] = child
    return False


def _matches_extra(capture: _Capture, error: ErrorDetails) -> bool:
    """Typed extras can report the same location as a field populated by alias."""
    config = capture.model.model_config
    loc = error["loc"]
    return (
        config.get("extra") == "allow"
        and config.get("loc_by_alias") is False
        and _matches_input(_lookup(capture.current.data, loc[:1]), loc[1:], error["input"])
    )


def _partial(capture: _Capture, errors: list[ErrorDetails]) -> dict[str, Any]:
    source = capture.source.data
    if not isinstance(source, Mapping) or any(not error["loc"] for error in errors):
        return {}
    partial, owners = _input_owners(capture)
    for error in errors:
        loc = error["loc"]
        if not isinstance(loc[0], str) or (len(loc) == 1 and error["type"] == "invalid_key"):
            continue
        # Extra keys are already raw input keys, even with loc_by_alias=False.
        if not owners or (len(loc) == 1 and error["type"] == "extra_forbidden"):
            partial.pop(loc[0], None)
            continue
        failed: set[str] = set()
        for end in range(1, len(loc) + 1):
            failed.update(owners.get(loc[:end], ()))
        if failed and loc[0] not in failed and _matches_extra(capture, error):
            partial.pop(loc[0], None)
            # Identical values can make the location ambiguous. In that case
            # exclude both possible inputs rather than retaining a failed one.
            selected = capture.current.aliases.get(loc[0])
            if selected is None or not _matches_input(selected[1], loc[1:], error["input"]):
                continue
        for key in failed or {loc[0]}:
            partial.pop(key, None)
    return partial


def validate_with_recovery(
    model: type[Model], data: Any, *, strict: bool | None, context: Any
) -> ParseResult[Model]:
    """Run one normal validation, retaining original fields and Pydantic diagnostics."""
    paths = _alias_paths(model)
    initial = _snapshot(paths, data)
    capture = _Capture(model, paths, initial if isinstance(data, Mapping) else None, initial)
    token = _pending.set(capture)
    try:
        value = model.model_validate(data, strict=strict, context=context)
    except ValidationError as exc:
        errors = exc.errors()
        issues = tuple(
            ParseError(".".join(map(str, e["loc"])), e["msg"], e["type"], e.get("input"))
            for e in errors
        )
        return ParseResult(None, _partial(capture, errors), issues)
    except ParseLimitError as exc:
        return ParseResult(
            None, {}, (ParseError("", str(exc), "parse_limit", capture.source.data),)
        )
    finally:
        _pending.reset(token)
    return ParseResult(value, {}, ())
