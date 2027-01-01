"""
tests.test_hyper_schema
~~~~~~~~~~~~~~~~~~~~~~~

A hyper-schema validates with the keywords of its draft (#14).
"""

import pytest

from jsonspec.reference.providers import SpecProvider
from jsonspec.validators import ValidationError, load


@pytest.mark.parametrize("draft", ["draft-03", "draft-04"])
def test_hyper_schema_validates_a_schema(draft):
    provider = SpecProvider()
    schema = {
        "$schema": "http://json-schema.org/{}/hyper-schema#".format(draft),
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "links": [{"href": "/customers", "rel": "create"}],
    }
    validator = load(provider[draft + "/hyper-schema"], provider=provider)
    assert validator.validate(schema)["properties"]["name"]["type"] == "string"
    if draft == "draft-04":
        # the bundled draft-03 links schema is a copy of json-ref: no checks
        with pytest.raises(ValidationError):
            validator.validate({"links": [{"rel": "create"}]})  # href is required
