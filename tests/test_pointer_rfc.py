"""
tests.test_pointer_rfc
~~~~~~~~~~~~~~~~~~~~~~

JSON Pointer as RFC 6901 defines it.
"""

import pytest

from jsonspec.pointer import DocumentPointer, ExtractError, ParseError, Pointer, extract
from jsonspec.reference import resolve

RFC_DOCUMENT = {
    "foo": ["bar", "baz"],
    "": 0,
    "a/b": 1,
    "c%d": 2,
    "e^f": 3,
    "g|h": 4,
    "i\\j": 5,
    'k"l': 6,
    " ": 7,
    "m~n": 8,
}


@pytest.mark.parametrize(
    "fragment, expected",
    [
        ("#", RFC_DOCUMENT),
        ("#/foo", ["bar", "baz"]),
        ("#/foo/0", "bar"),
        ("#/", 0),
        ("#/a~1b", 1),
        ("#/c%25d", 2),
        ("#/e%5Ef", 3),
        ("#/g%7Ch", 4),
        ("#/i%5Cj", 5),
        ("#/k%22l", 6),
        ("#/%20", 7),
        ("#/m~0n", 8),
    ],
)
def test_uri_fragment_representation(fragment, expected):
    # RFC 6901, section 6
    assert DocumentPointer(fragment).extract(RFC_DOCUMENT) == expected
    assert resolve(RFC_DOCUMENT, fragment) == expected


@pytest.mark.parametrize(
    "fragment, key",
    [
        ("#/c%25d", "c%d"),
        ("#/%20", " "),
        ("#/e%5Ef", "e^f"),
        ("#/a~1b", "a/b"),
        ("#/caf%C3%A9", "caf\xe9"),
    ],
)
def test_a_document_pointer_round_trips(fragment, key):
    pointer = DocumentPointer(fragment)
    again = DocumentPointer(str(pointer))
    assert again == pointer
    assert again.extract({key: "found"}) == "found"


def test_the_json_string_form_is_not_decoded():
    assert extract({"c%25d": 1, "c%d": 2}, "/c%25d") == 1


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
