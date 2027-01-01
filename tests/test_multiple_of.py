"""
tests.test_multiple_of
~~~~~~~~~~~~~~~~~~~~~~

multipleOf (draft-04) and divisibleBy (draft-03) are exact at any magnitude.
"""

import pytest

from jsonspec.validators import ValidationError, load

KEYWORDS = [
    ("http://json-schema.org/draft-03/schema#", "divisibleBy"),
    ("http://json-schema.org/draft-04/schema#", "multipleOf"),
]


@pytest.mark.parametrize("spec, keyword", KEYWORDS)
@pytest.mark.parametrize(
    "factor, data",
    [(0.5, 1e308), (0.01, 0.07), (0.0001, 0.0075), (2, 10**400)],
    ids=["0.5|1e308", "0.01|0.07", "0.0001|0.0075", "2|10**400"],
)
def test_multiple(spec, keyword, factor, data):
    assert load({keyword: factor}, spec=spec).validate(data) == data


@pytest.mark.parametrize("spec, keyword", KEYWORDS)
@pytest.mark.parametrize(
    "factor, data",
    [(0.123456789, 1e308), (0.01, 0.075), (3, 10**400)],
    ids=["0.123456789|1e308", "0.01|0.075", "3|10**400"],
)
def test_not_multiple(spec, keyword, factor, data):
    with pytest.raises(ValidationError):
        load({keyword: factor}, spec=spec).validate(data)
