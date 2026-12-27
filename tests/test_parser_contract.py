from typing import Annotated, Any

import pytest
from pydantic import TypeAdapter, ValidationError

from stringent import (
    Format,
    Json,
    ParsableModel,
    ParseConfigError,
    ParseMismatch,
    Parser,
    PatternSyntaxError,
    Regex,
)


class Tagged(Parser):
    def _parse(self, value: str) -> dict[str, str]:
        if not value.startswith("@"):
            raise ParseMismatch("Expected a leading @")
        return {"name": value[1:]}


@pytest.mark.parametrize(
    ("parser", "text"),
    [
        (Json(), '{"name":"Ada"}'),
        (Format("user={name}"), "user=Ada"),
        (Regex(r"@(?P<name>\w+)"), "@Ada"),
        (Tagged(), "@Ada"),
        (Json() | Tagged(), "@Ada"),
    ],
)
def test_parse_contract(parser: Parser, text: str) -> None:
    assert parser.parse(text) == {"name": "Ada"}
    with pytest.raises(ParseMismatch):
        parser.parse("unmatched")
    for invalid in (None, 42, {"name": "Ada"}):
        with pytest.raises(TypeError, match="Expected string"):
            parser.parse(invalid)  # type: ignore[arg-type]


def test_syntax_errors_are_configuration_errors() -> None:
    assert issubclass(PatternSyntaxError, ParseConfigError)
    assert not issubclass(PatternSyntaxError, ValueError)
    with pytest.raises(ParseConfigError):
        Format("{")
    with pytest.raises(ParseConfigError):
        Regex("(")


class LazyRegex(Parser):
    def _parse(self, value: str) -> dict[str, Any]:
        return Regex("no named groups").parse(value)


class InvalidResult(Parser):
    def _parse(self, value: str) -> dict[str, Any]:
        return []  # type: ignore[return-value]


@pytest.mark.parametrize(
    ("parser", "error"),
    [(LazyRegex(), PatternSyntaxError), (InvalidResult(), ParseConfigError)],
)
def test_configuration_errors_abort_all_fallback(parser: Parser, error: type[Exception]) -> None:
    configured = parser

    class Record(ParsableModel):
        parser = configured
        name: str

    with pytest.raises(error):
        parser.parse("Ada")
    with pytest.raises(error):
        (parser | Format("{name}")).parse("Ada")
    with pytest.raises(error):
        Record.model_validate("Ada")
    with pytest.raises(error):
        Record.try_validate("Ada")
    with pytest.raises(error):
        TypeAdapter(Annotated[dict[str, str], parser]).validate_python("Ada")
    with pytest.raises(error):
        TypeAdapter(Annotated[dict[str, str], parser] | str).validate_python("Ada")
    with pytest.raises(error):
        TypeAdapter(Record | str).validate_python("Ada")


def test_custom_parser_requires_one_shared_base() -> None:
    class Unrelated:
        def parse(self, value: str) -> dict[str, str]:
            return {"name": value}

    with pytest.raises(ParseConfigError, match="Parser instance"):

        class InvalidParser(ParsableModel):
            parser = Unrelated()  # type: ignore[assignment]

    with pytest.raises(TypeError):
        Json() | Unrelated()  # type: ignore[operator]


def test_custom_parser_is_interchangeable_across_boundaries() -> None:
    tagged = Tagged()

    class Contact(ParsableModel):
        parser = tagged
        name: str

    field = TypeAdapter(Annotated[dict[str, str], tagged])
    assert Contact.model_validate("@Ada").name == "Ada"
    assert Contact.try_validate("@Ada").unwrap().name == "Ada"
    assert (tagged | Format("user={name}")).parse("user=Ada") == tagged.parse("@Ada")
    assert (Json() | tagged).parse("@Ada") == tagged.parse("@Ada")
    assert field.validate_python("@Ada") == {"name": "Ada"}
    with pytest.raises(ValidationError) as exc:
        field.validate_python("Ada")
    assert exc.value.errors()[0]["type"] == "parse_mismatch"


def test_noncallable_hook_fails_at_definition() -> None:
    with pytest.raises(ParseConfigError, match="_parse must be callable"):

        class Broken(Parser):
            _parse = None  # type: ignore[assignment]


def test_parser_cannot_override_public_entry_point() -> None:
    with pytest.raises(ParseConfigError, match="Implement _parse"):

        class Override(Parser):
            def parse(self, value: str) -> dict[str, Any]:  # type: ignore[misc]
                return {}


def test_virtual_parser_registration_is_rejected() -> None:
    class External:
        def parse(self, value: str) -> dict[str, str]:
            return {"name": value}

    with pytest.raises(TypeError, match="virtual subclasses"):
        Parser.register(External)
    assert not isinstance(External(), Parser)
