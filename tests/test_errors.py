"""
tests.tests_errors
~~~~~~~~~~~~~~~~~~

"""

import pytest

from jsonspec.validators import load
from jsonspec.validators.exceptions import ValidationError

from . import fixture


def test_check():
    validator = load(fixture("five.schema.json"))

    with pytest.raises(ValidationError):
        validator.validate({"creditcard": {"provider": "visa"}})


def test_check_2():
    validator = load(fixture("five.schema.json"))

    with pytest.raises(ValidationError):
        validator.validate(
            {"creditcard": {"provider": "mastercard", "securitycode": 123}}
        )
