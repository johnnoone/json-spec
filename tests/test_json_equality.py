"""
tests.test_json_equality
~~~~~~~~~~~~~~~~~~~~~~~~

enum and uniqueItems compare values as JSON does, not as Python does.
"""

import pytest

from jsonspec.validators import ValidationError, load

SPECS = [
    "http://json-schema.org/draft-03/schema#",
    "http://json-schema.org/draft-04/schema#",
]


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize(
    "enum, data",
    [
        ([False], 0),
        ([True], 1),
        ([0], False),
        ([1], True),
        ([[False]], [0]),
        ([{"a": True}], {"a": 1}),
    ],
)
def test_enum_tells_booleans_from_numbers(spec, enum, data):
    with pytest.raises(ValidationError):
        load({"enum": enum}, spec=spec).validate(data)


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize(
    "enum, data",
    [
        ([1], 1.0),
        ([1.0], 1),
        ([{"a": 1, "b": 2}], {"b": 2, "a": 1}),
        ([[1, {"x": 2.0}]], [1.0, {"x": 2}]),
    ],
)
def test_enum_matches_equal_json(spec, enum, data):
    assert load({"enum": enum}, spec=spec).validate(data) == data


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize(
    "data",
    [
        [{"a": 1, "b": 2}, {"b": 2, "a": 1}],
        [1, 1.0],
        [[1], [1.0]],
    ],
)
def test_unique_items_rejects_equal_json(spec, data):
    with pytest.raises(ValidationError):
        load({"uniqueItems": True}, spec=spec).validate(data)


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize(
    "data",
    [
        [False, 0],
        [True, 1],
        [[False], [0]],
        [{"a": True}, {"a": 1}],
        [1, 1.5],
    ],
)
def test_unique_items_tells_booleans_from_numbers(spec, data):
    assert load({"uniqueItems": True}, spec=spec).validate(data) == data
