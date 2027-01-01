"""
tests.test_ref_values
~~~~~~~~~~~~~~~~~~~~~

Only a string $ref is a reference, and a reference must lead somewhere.
"""

import pytest

from jsonspec.pointer import extract
from jsonspec.reference import resolve
from jsonspec.validators import CompilationError, load


def test_a_non_string_ref_is_no_reference():
    # JSON Reference: a $ref that is not a string SHOULD NOT be a reference
    document = {"properties": {"$ref": {"type": "string"}}}
    assert resolve(document, "#/properties/$ref") == {"type": "string"}
    assert extract(document, "/properties/$ref") == {"type": "string"}
    schema = {"properties": {"$ref": {"type": "string"}}}
    assert load(schema).validate({"$ref": "x"}) == {"$ref": "x"}


@pytest.mark.parametrize(
    "schema",
    [
        {
            "definitions": {"a": {"$ref": "#/definitions/a"}},
            "properties": {"p": {"$ref": "#/definitions/a"}},
        },
        {
            "definitions": {
                "a": {"$ref": "#/definitions/b"},
                "b": {"$ref": "#/definitions/a"},
            },
            "properties": {"p": {"$ref": "#/definitions/a"}},
        },
        {"$ref": "#"},
    ],
)
def test_a_cycle_of_refs_fails_to_compile(schema):
    with pytest.raises(CompilationError, match="cycle"):
        load(schema).validate({"p": 1})
