"""
tests.test_ref_values
~~~~~~~~~~~~~~~~~~~~~

Only a string $ref is a reference, and a reference must lead somewhere.
"""


from jsonspec.pointer import extract
from jsonspec.reference import resolve
from jsonspec.validators import load


def test_a_non_string_ref_is_no_reference():
    # JSON Reference: a $ref that is not a string SHOULD NOT be a reference
    document = {"properties": {"$ref": {"type": "string"}}}
    assert resolve(document, "#/properties/$ref") == {"type": "string"}
    assert extract(document, "/properties/$ref") == {"type": "string"}
    schema = {"properties": {"$ref": {"type": "string"}}}
    assert load(schema).validate({"$ref": "x"}) == {"$ref": "x"}
