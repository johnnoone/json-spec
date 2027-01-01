"""
tests.test_malformed
~~~~~~~~~~~~~~~~~~~~

A schema that is not an object fails to compile; it does not crash (#3).
"""

import pytest

from jsonspec.validators import CompilationError, load

SPECS = [
    "http://json-schema.org/draft-03/schema#",
    "http://json-schema.org/draft-04/schema#",
]


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize(
    "schema",
    [
        [],
        "string",
        {"properties": {"a": []}},
        {"properties": {"a": "string"}},
        {"items": [[]]},
        {"patternProperties": {"x": []}},
        {"definitions": {"a": 1}, "properties": {"b": {"$ref": "#/definitions/a"}}},
    ],
    ids=repr,
)
def test_a_schema_that_is_no_object_fails_to_compile(spec, schema):
    with pytest.raises(CompilationError):
        load(schema, spec=spec).validate({"a": 1, "b": 1, "x": 1})


def test_all_of_member_that_is_no_object_fails_to_compile():
    with pytest.raises(CompilationError):
        load({"allOf": [[]]})
