"""
tests.test_small_fixes
~~~~~~~~~~~~~~~~~~~~~~
"""

import pytest

from jsonspec.pointer import DocumentPointer, Pointer
from jsonspec.reference import LocalRegistry
from jsonspec.reference.exceptions import Forbidden
from jsonspec.validators import ValidationError, load
from jsonspec.validators.util import validate_utc_millisec


def test_pointers_compare_by_value():
    assert Pointer("/a/b") == Pointer("/a/b")
    assert Pointer("/a/b") != Pointer("/a/c")
    assert Pointer("/a/b") == "/a/b"
    assert DocumentPointer("doc#/a") == DocumentPointer("doc#/a")
    assert DocumentPointer("doc#/a") != DocumentPointer("doc#/b")
    assert DocumentPointer("doc#/a") == "doc#/a"
    assert DocumentPointer("doc#/a") != 42


def test_pointers_are_hashable():
    assert {Pointer("/a"), Pointer("/a")} == {Pointer("/a")}
    assert len({DocumentPointer("doc#/a"), DocumentPointer("doc#/a")}) == 1


def test_forbidden_is_raised():
    registry = LocalRegistry({})
    with pytest.raises(Forbidden):
        registry["<local>"] = {}
    with pytest.raises(Forbidden):
        del registry["<local>"]


def test_messages_name_the_value():
    with pytest.raises(ValidationError) as error:
        validate_utc_millisec("soon")
    assert error.value.args[0] == "'soon' is not a valid utc millis"

    schema = {"divisibleBy": 3}
    with pytest.raises(ValidationError) as error:
        load(schema, spec="http://json-schema.org/draft-03/schema#").validate(4)
    assert "Not a multiple of 3" in repr(error.value.flatten())


@pytest.mark.parametrize(
    "spec",
    [
        "http://json-schema.org/draft-03/schema#",
        "http://json-schema.org/draft-04/schema#",
    ],
)
def test_format_errors_say_why_and_where(spec):
    schema = {"properties": {"mail": {"format": "email"}}}
    with pytest.raises(ValidationError) as error:
        load(schema, spec=spec).validate({"mail": "nobody"})
    assert error.value.flatten() == {"#/mail": {"'nobody' is not a valid email"}}


def test_expected_failures_log_nothing(caplog):
    from jsonspec.operations import check
    from jsonspec.pointer import ExtractError, extract

    with caplog.at_level("INFO"):
        with pytest.raises(ExtractError):
            extract({"foo": []}, "/foo/2")
        assert check({"foo": []}, "/foo/2", "x") is False
        with pytest.raises(ValidationError):
            load({"format": "email"}).validate("nobody")
    assert caplog.records == []


@pytest.mark.parametrize("operation", ["add", "replace"])
def test_add_and_replace_at_the_root_replace_the_document(operation):
    # RFC 6902, 4.1 and 4.3
    from jsonspec import operations

    document = {"a": 1}
    assert getattr(operations, operation)(document, "", {"b": 2}) == {"b": 2}
    assert document == {"a": 1}


def test_draft03_schema_dependency_checks_the_object_and_keeps_it():
    spec = "http://json-schema.org/draft-03/schema#"
    schema = {"dependencies": {"c": {"properties": {"a": {"type": "integer"}}}}}
    assert load(schema, spec=spec).validate({"c": "x", "a": 1}) == {"c": "x", "a": 1}
    with pytest.raises(ValidationError):
        load(schema, spec=spec).validate({"c": "x", "a": "s"})
    schema = {
        "dependencies": {"c": {}},
        "properties": {"c": {"type": "array"}},
    }
    with pytest.raises(ValidationError):
        load(schema, spec=spec).validate({"c": "x"})
