"""
tests.test_pointer_rfc
~~~~~~~~~~~~~~~~~~~~~~

JSON Pointer as RFC 6901 defines it.
"""

import pytest

from jsonspec.pointer import ExtractError, ParseError, Pointer, extract


@pytest.mark.parametrize(
    "token", ["01", "00", "-1", "+1", "1.0", "\u0661", "\xb2", " 1"]
)
def test_array_indexes_are_ascii_without_leading_zeros(token):
    # RFC 6901, section 4: array-index = %x30 / ( %x31-39 *(%x30-39) )
    with pytest.raises(ExtractError):
        extract(["a", "b", "c"], "/" + token)


def test_array_index_zero_and_ten():
    assert extract(list(range(11)), "/0") == 0
    assert extract(list(range(11)), "/10") == 10


@pytest.mark.parametrize("pointer", ["/~2", "/~", "/a~", "/~a"])
def test_a_tilde_escapes_only_0_and_1(pointer):
    # RFC 6901, section 3: escaped = "~" ( "0" / "1" )
    with pytest.raises(ParseError):
        Pointer(pointer)


def test_parse_error_names_the_pointer():
    with pytest.raises(ParseError) as error:
        Pointer("foo")
    assert error.value.pointer == "foo"
