"""
tests.test_pointer_rfc
~~~~~~~~~~~~~~~~~~~~~~

JSON Pointer as RFC 6901 defines it.
"""

import pytest

from jsonspec.pointer import ParseError, Pointer


@pytest.mark.parametrize("pointer", ["/~2", "/~", "/a~", "/~a"])
def test_a_tilde_escapes_only_0_and_1(pointer):
    # RFC 6901, section 3: escaped = "~" ( "0" / "1" )
    with pytest.raises(ParseError):
        Pointer(pointer)


def test_parse_error_names_the_pointer():
    with pytest.raises(ParseError) as error:
        Pointer("foo")
    assert error.value.pointer == "foo"
