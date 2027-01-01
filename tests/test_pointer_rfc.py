"""
tests.test_pointer_rfc
~~~~~~~~~~~~~~~~~~~~~~

JSON Pointer as RFC 6901 defines it.
"""

import pytest

from jsonspec.pointer import ParseError, Pointer


def test_parse_error_names_the_pointer():
    with pytest.raises(ParseError) as error:
        Pointer("foo")
    assert error.value.pointer == "foo"
