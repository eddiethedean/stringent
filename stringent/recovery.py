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
class _Capture:
    model: type[BaseModel]
    original: dict[Any, Any] | None
    current: Any

    @property
    def source(self) -> Any:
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
        if isinstance(value, Mapping):
            value = dict(value)
        capture.current = value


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


def _selected_path(data: Any, paths: list[_Path]) -> _Path | None:
    for path in paths:
        if _lookup(data, path) is not _MISSING:
            return path
    return None


def _input_owners(
    model: type[BaseModel], source: Mapping[Any, Any], current: Any
) -> tuple[dict[str, Any], dict[_Path, set[str]]]:
    """Map diagnostic paths back to the original top-level inputs for each field."""
    config = model.model_config
    by_name = config.get("validate_by_name", config.get("populate_by_name", False))
    by_alias = config.get("validate_by_alias", True)
    loc_by_alias = config.get("loc_by_alias", True)
    partial: dict[str, Any] = {}
    owners: dict[_Path, set[str]] = {}
    for name, field in model.model_fields.items():
        alias = field.validation_alias
        if alias is None or not by_alias:
            if name in source:
                partial[name] = source[name]
            continue

        paths = _paths(name, alias, by_name)
        original = _selected_path(source, paths)
        if original is not None:
            key = str(original[0])
            partial[key] = source[key]
        # A single alias already identifies the input in the diagnostic.
        if loc_by_alias and len(paths) == 1:
            continue

        selected = original
        if len(paths) > 1 and current is not source:
            # A before-validator may have switched which alias Pydantic saw.
            selected = _selected_path(current, paths)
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
                and source[name] is _lookup(current, selected)
            ):
                keys.add(name)
        else:
            keys.update(str(path[0]) for path in paths)
    if config.get("extra") == "allow":
        partial.update((k, v) for k, v in source.items() if isinstance(k, str))
    return partial, owners


def _matches_extra(capture: _Capture, error: ErrorDetails) -> bool:
    """Typed extras can report the same location as a field populated by alias."""
    config = capture.model.model_config
    return (
        config.get("extra") == "allow"
        and config.get("loc_by_alias") is False
        and _lookup(capture.current, error["loc"]) is error["input"]
    )


def _partial(capture: _Capture, errors: list[ErrorDetails]) -> dict[str, Any]:
    source = capture.source
    if not isinstance(source, Mapping) or any(not error["loc"] for error in errors):
        return {}
    partial, owners = _input_owners(capture.model, source, capture.current)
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
            alias = capture.model.model_fields[loc[0]].validation_alias
            if alias is not None:
                selected = _selected_path(capture.current, _paths(loc[0], alias, False))
                if (
                    selected is None
                    or _lookup(capture.current, selected + loc[1:]) is not error["input"]
                ):
                    continue
        for key in failed or {loc[0]}:
            partial.pop(key, None)
    return partial


def validate_with_recovery(
    model: type[Model], data: Any, *, strict: bool | None, context: Any
) -> ParseResult[Model]:
    """Run one normal validation, retaining original fields and Pydantic diagnostics."""
    capture = _Capture(model, dict(data) if isinstance(data, Mapping) else None, data)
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
        return ParseResult(None, {}, (ParseError("", str(exc), "parse_limit", capture.source),))
    finally:
        _pending.reset(token)
    return ParseResult(value, {}, ())
