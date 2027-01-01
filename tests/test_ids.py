"""
tests.test_ids
~~~~~~~~~~~~~~

A schema's ids, at its root or inside it, name the subschemas they sit in.
"""

import pytest

from jsonspec.validators import ValidationError, load

SPECS = [
    "http://json-schema.org/draft-03/schema#",
    "http://json-schema.org/draft-04/schema#",
]


def check(validator, valid, invalid):
    assert validator.validate(valid) == valid
    with pytest.raises(ValidationError):
        validator.validate(invalid)


@pytest.mark.parametrize("spec", SPECS)
def test_root_id_with_local_ref(spec):
    schema = {
        "id": "http://example.com/root.json",
        "definitions": {"foo": {"type": "integer"}},
        "properties": {"foo": {"$ref": "#/definitions/foo"}},
    }
    check(load(schema, spec=spec), {"foo": 1}, {"foo": "one"})


@pytest.mark.parametrize("spec", SPECS)
def test_ref_to_embedded_id(spec):
    schema = {
        "id": "http://example.com/root.json",
        "definitions": {"foo": {"id": "foo.json", "type": "integer"}},
        "properties": {"foo": {"$ref": "http://example.com/foo.json"}},
    }
    check(load(schema, spec=spec), {"foo": 1}, {"foo": "one"})


@pytest.mark.parametrize("spec", SPECS)
def test_plain_name_fragment(spec):
    schema = {
        "definitions": {"foo": {"id": "#foo", "type": "integer"}},
        "properties": {"foo": {"$ref": "#foo"}},
    }
    check(load(schema, spec=spec), {"foo": 1}, {"foo": "one"})


@pytest.mark.parametrize("spec", SPECS)
def test_plain_name_fragment_in_remote_document(spec):
    provider = {
        "http://example.com/remote.json": {
            "definitions": {
                "refToInteger": {"$ref": "#foo"},
                "A": {"id": "#foo", "type": "integer"},
            }
        }
    }
    schema = {"$ref": "http://example.com/remote.json#/definitions/refToInteger"}
    check(load(schema, spec=spec, provider=provider), 1, "one")


@pytest.mark.parametrize("spec", SPECS)
def test_recursive_refs_between_embedded_ids(spec):
    schema = {
        "id": "http://example.com/tree",
        "type": "object",
        "properties": {"nodes": {"type": "array", "items": {"$ref": "node"}}},
        "definitions": {
            "node": {
                "id": "http://example.com/node",
                "type": "object",
                "properties": {
                    "value": {"type": "number"},
                    "subtree": {"$ref": "tree"},
                },
            }
        },
    }
    valid = {"nodes": [{"value": 1, "subtree": {"nodes": [{"value": 1.1}]}}]}
    invalid = {"nodes": [{"value": 1, "subtree": {"nodes": [{"value": "x"}]}}]}
    check(load(schema, spec=spec), valid, invalid)


@pytest.mark.parametrize("spec", SPECS)
def test_ref_ignores_a_sibling_id(spec):
    schema = {
        "id": "http://example.com/base/",
        "definitions": {
            "foo": {"id": "http://example.com/foo.json", "type": "string"},
            "base_foo": {"id": "foo.json", "type": "integer"},
        },
        "properties": {
            "value": {"id": "http://example.com/", "$ref": "foo.json"},
        },
    }
    check(load(schema, spec=spec), {"value": 1}, {"value": "one"})


def test_id_inside_enum_names_nothing():
    schema = {
        "definitions": {
            "in_enum": {"enum": [{"id": "http://example.com/x.json", "type": "null"}]},
            "real": {"id": "http://example.com/x.json", "type": "string"},
        },
        "properties": {"value": {"$ref": "http://example.com/x.json"}},
    }
    check(load(schema), {"value": "one"}, {"value": None})


def test_ids_do_not_leak_into_the_provider():
    provider = {}
    first = {"definitions": {"a": {"id": "http://example.com/a", "type": "integer"}}}
    second = {
        "definitions": {"a": {"id": "http://example.com/a", "type": "string"}},
        "properties": {"value": {"$ref": "http://example.com/a"}},
    }
    load(first, provider=provider).validate({})
    load(second, uri="http://example.com/second.json", provider=provider)
    assert provider == {}
    check(load(second, provider=provider), {"value": "one"}, {"value": 1})


def test_a_plain_name_defined_beside_a_ref():
    # the $ref object's own id is ignored, not the ids of the subschemas in it
    schema = {"definitions": {"a": {"id": "#foo", "type": "integer"}}, "$ref": "#foo"}
    assert load(schema).validate(1) == 1
    with pytest.raises(ValidationError):
        load(schema).validate("x")


def test_refs_inside_a_plain_name_subschema_point_at_the_document():
    schema = {
        "required": ["r"],
        "definitions": {
            "a": {"id": "#foo", "properties": {"q": {"$ref": "#"}}},
            "i": {"type": "integer"},
            "b": {"id": "#bar", "properties": {"p": {"$ref": "#/definitions/i"}}},
        },
        "properties": {"x": {"$ref": "#foo"}, "y": {"$ref": "#bar"}},
    }
    # x.q must satisfy the whole schema, which requires r
    with pytest.raises(ValidationError):
        load(schema).validate({"r": 1, "x": {"q": {}}})
    assert load(schema).validate({"r": 1, "x": {"q": {"r": 2}}})
    with pytest.raises(ValidationError):
        load(schema).validate({"r": 1, "y": {"p": "s"}})
    assert load(schema).validate({"r": 1, "y": {"p": 3}})


def test_the_draft_04_core_id_example():
    # draft-04 core, section 7.2.2: "t/inner.json#a" names a subschema
    schema = {
        "id": "http://x.y.z/rootschema.json#",
        "definitions": {
            "s2": {
                "id": "otherschema.json",
                "definitions": {"n": {"id": "t/inner.json#a", "type": "integer"}},
            }
        },
        "properties": {"x": {"$ref": "http://x.y.z/t/inner.json#a"}},
    }
    assert load(schema).validate({"x": 1})
    with pytest.raises(ValidationError):
        load(schema).validate({"x": "s"})


def test_a_ref_on_the_way_is_followed_from_its_base():
    provider = {
        "http://x.test/other.json": {
            "definitions": {"i": {"type": "integer"}, "k": {"$ref": "#/definitions/i"}}
        }
    }
    schema = {
        "definitions": {"a": {"$ref": "other.json"}},
        "properties": {
            "x": {"$ref": "#/definitions/a/definitions/i"},
            "y": {"$ref": "#/definitions/a/definitions/k"},
        },
    }
    validator = load(schema, uri="http://x.test/root.json", provider=provider)
    assert validator.validate({"x": 1, "y": 2})
    with pytest.raises(ValidationError):
        validator.validate({"x": "s"})
    with pytest.raises(ValidationError):
        validator.validate({"y": "s"})


def test_ids_under_a_urn_base():
    # urljoin knows no urn: a fragment still joins onto any base
    schema = {
        "id": "urn:uuid:deadbeef-1234-ff00-00ff-4321feebdaed",
        "properties": {
            "foo": {"$ref": "urn:uuid:deadbeef-1234-ff00-00ff-4321feebdaed#something"},
            "bar": {"$ref": "#/definitions/bar"},
        },
        "definitions": {"bar": {"id": "#something", "type": "string"}},
    }
    assert load(schema).validate({"foo": "x", "bar": "y"})
    with pytest.raises(ValidationError):
        load(schema).validate({"foo": 12})
    with pytest.raises(ValidationError):
        load(schema).validate({"bar": 12})
