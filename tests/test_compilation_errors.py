"""
tests.test_compilation_errors
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A schema jsonspec cannot use raises CompilationError, with a message.
"""

import pytest

from jsonspec.validators import CompilationError, load
from jsonspec.validators.factorize import register
from jsonspec.validators.formats import register as register_format


@pytest.mark.parametrize(
    "schema, needle",
    [
        ({"$ref": "#nowhere"}, "#nowhere"),
        ({"$ref": "#/definitions/missing"}, "/definitions/missing"),
        ({"$ref": "http://nowhere.invalid/schema.json"}, "nowhere.invalid"),
        (
            {
                "definitions": {"a": {"$schema": "unknown:spec"}},
                "$ref": "#/definitions/a",
            },
            "unknown:spec",
        ),
    ],
)
def test_an_unusable_reference_fails_to_compile(schema, needle):
    with pytest.raises(CompilationError) as error:
        load(schema).validate(1)
    assert needle in str(error.value.args[0])


def test_registering_without_a_name_fails():
    with pytest.raises(CompilationError):
        register(lambda *args: None)
    with pytest.raises(CompilationError):
        register_format(lambda obj: obj)
