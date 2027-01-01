"""
tests.test_patch_rfc
~~~~~~~~~~~~~~~~~~~~

JSON Patch operations as RFC 6902 defines them.
"""

import pytest

from jsonspec.operations import Error, add, check, copy, move


@pytest.mark.parametrize("index", ["3", "5"])
def test_add_past_the_end_of_an_array_fails(index):
    # RFC 6902, 4.1: the index MUST NOT be greater than the number of elements
    with pytest.raises(Error):
        add({"foo": [1, 2]}, "/foo/" + index, 9)


def test_add_at_the_end_of_an_array():
    assert add({"foo": [1, 2]}, "/foo/2", 9) == {"foo": [1, 2, 9]}
    assert add({"foo": [1, 2]}, "/foo/-", 9) == {"foo": [1, 2, 9]}


@pytest.mark.parametrize(
    "dest, src",
    [("/a/0/x", "/a/0"), ("/x", ""), ("/a/b", "/a")],
)
def test_move_into_a_child_fails(dest, src):
    # RFC 6902, 4.4: from MUST NOT be a proper prefix of path
    with pytest.raises(Error):
        move({"a": [{"k": 1}, {"k": 2}]}, dest, src)


def test_move_to_itself_and_to_a_sibling():
    assert move({"a": {"b": 1}}, "/a", "/a") == {"a": {"b": 1}}
    assert move({"a": 1, "ab": 2}, "/abc", "/a") == {"ab": 2, "abc": 1}


@pytest.mark.parametrize(
    "value, expected",
    [(True, 1), (0, False), ([1], [True]), ({"a": 1}, {"a": True}), (1, "1")],
)
def test_check_compares_json_types(value, expected):
    # RFC 6902, 4.6: the values are equal only if of the same JSON type
    assert check({"a": value}, "/a", expected) is False


def test_check_numbers_by_value():
    assert check({"a": 1}, "/a", 1.0) is True
    assert check({"a": {"x": [1, 2]}}, "/a", {"x": [1.0, 2]}) is True


@pytest.mark.parametrize(
    "call",
    [
        lambda: move({"a": 1}, "/b", "/missing"),
        lambda: copy({"a": 1}, "/b", "/missing"),
        lambda: copy({"a": [1]}, "/b", "/a/-"),
        lambda: add({"foo": [1]}, "/foo/bar", 9),
        lambda: add({"foo": [1]}, "/foo/01", 9),
    ],
)
def test_operations_raise_their_own_error(call):
    with pytest.raises(Error):
        call()
