"""
tests.test_small_fixes
~~~~~~~~~~~~~~~~~~~~~~
"""

import pytest

from jsonspec.pointer import DocumentPointer, Pointer
from jsonspec.reference import LocalRegistry
from jsonspec.reference.exceptions import Forbidden

def test_pointers_compare_by_value():
    assert Pointer("/a/b") == Pointer("/a/b")
    assert Pointer("/a/b") != Pointer("/a/c")
    assert Pointer("/a/b") == "/a/b"
    assert DocumentPointer("doc#/a") == DocumentPointer("doc#/a")
    assert DocumentPointer("doc#/a") != DocumentPointer("doc#/b")
    assert DocumentPointer("doc#/a") == "doc#/a"
    assert DocumentPointer("doc#/a") != 42


def test_pointers_are_hashable():
    assert {Pointer("/a"), Pointer("/a")} == {Pointer("/a")}
    assert len({DocumentPointer("doc#/a"), DocumentPointer("doc#/a")}) == 1


def test_forbidden_is_raised():
    registry = LocalRegistry({})
    with pytest.raises(Forbidden):
        registry["<local>"] = {}
    with pytest.raises(Forbidden):
        del registry["<local>"]
