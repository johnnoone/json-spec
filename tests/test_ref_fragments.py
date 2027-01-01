"""
tests.test_ref_fragments
~~~~~~~~~~~~~~~~~~~~~~~~

A $ref is a URI: the JSON pointer in its fragment is percent-decoded
(RFC 6901, section 6) before it is followed. A plain pointer is not.
"""

import pytest

from jsonspec.pointer import extract
from jsonspec.validators import ValidationError, load

SPECS = [
    "http://json-schema.org/draft-03/schema#",
    "http://json-schema.org/draft-04/schema#",
]


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize(
    "key, ref",
    [
        ("percent%field", "#/definitions/percent%25field"),
        ('foo"bar', "#/definitions/foo%22bar"),
        ("a b", "#/definitions/a%20b"),
        ("literal%25", "#/definitions/literal%2525"),
        ("slash/field", "#/definitions/slash~1field"),
        ("café", "#/definitions/caf%C3%A9"),
    ],
)
def test_ref_fragment_is_percent_decoded(spec, key, ref):
    schema = {
        "definitions": {key: {"type": "integer"}},
        "properties": {"value": {"$ref": ref}},
    }
    validator = load(schema, spec=spec)
    assert validator.validate({"value": 1}) == {"value": 1}
    with pytest.raises(ValidationError):
        validator.validate({"value": "one"})


def test_plain_pointer_is_not_percent_decoded():
    assert extract({"a%25b": 1, "a%b": 2}, "/a%25b") == 1
