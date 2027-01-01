"""
tests.test_defaults
~~~~~~~~~~~~~~~~~~~

Validation returns the data with the defaults of its schemas filled in.
The defaults are filled in after validation: they are never validated.
"""

import pytest

from jsonspec.reference.providers import SpecProvider
from jsonspec.validators import Factory, load


def test_issue_14_hyper_schema_validates_a_schema():
    provider = SpecProvider()
    schema = {
        "$schema": "http://json-schema.org/draft-04/hyper-schema#",
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "links": [
            {"href": "/customers", "rel": "create", "schema": {"$ref": "#"}},
        ],
    }
    saved = dict(Factory.compilers)
    Factory.compilers["http://json-schema.org/draft-04/hyper-schema#"] = (
        Factory.compilers["http://json-schema.org/draft-04/schema#"]
    )
    try:
        validator = load(provider["draft-04/hyper-schema"], provider=provider)
        result = validator.validate(schema)
    finally:
        Factory.compilers.clear()
        Factory.compilers.update(saved)
    # it ends, with the meta-schema's defaults filled in
    assert result["properties"]["name"]["type"] == "string"
    assert result["additionalItems"] == {}


def test_a_default_from_all_of_is_not_validated():
    # the default of "a" would fail "a"'s own schema: it is filled in, unchecked
    schema = {
        "allOf": [{"properties": {"a": {"default": "text"}}}],
        "properties": {"a": {"type": "integer"}},
    }
    assert load(schema).validate({}) == {"a": "text"}


@pytest.mark.parametrize(
    "combinator",
    [
        lambda sub: {"allOf": [sub]},
        lambda sub: {"anyOf": [sub]},
        lambda sub: {"oneOf": [sub]},
    ],
)
def test_combinator_defaults_reach_the_result(combinator):
    schema = combinator({"properties": {"a": {"default": 1}, "b": {"default": 2}}})
    assert load(schema).validate({"b": 3}) == {"a": 1, "b": 3}


def test_nested_defaults_merge():
    schema = {
        "allOf": [{"properties": {"a": {"properties": {"x": {"default": 1}}}}}],
        "properties": {"a": {"properties": {"y": {"default": 2}}}},
    }
    assert load(schema).validate({"a": {}}) == {"a": {"x": 1, "y": 2}}


@pytest.mark.parametrize(
    "schema, data, expected",
    [
        (
            {"allOf": [{"items": {"properties": {"a": {"default": 1}}}}]},
            [{}],
            [{"a": 1}],
        ),
        (
            {
                "allOf": [
                    {
                        "properties": {
                            "l": {"items": {"properties": {"a": {"default": 1}}}}
                        }
                    }
                ]
            },
            {"l": [{}]},
            {"l": [{"a": 1}]},
        ),
        (
            {"anyOf": [{"items": {"properties": {"a": {"default": 1}}}}]},
            [{}, {}],
            [{"a": 1}, {"a": 1}],
        ),
    ],
)
def test_defaults_inside_array_items_are_kept(schema, data, expected):
    assert load(schema).validate(data) == expected
