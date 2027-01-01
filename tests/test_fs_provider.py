"""
tests.tests_provider
~~~~~~~~~~~~~~~~~~~~

"""

import pytest

from jsonspec.reference import NotFound
from jsonspec.reference.providers import FilesystemProvider

from . import fixture_dir


def test_fs_provider():
    provider = FilesystemProvider(directory=fixture_dir)
    provider["first.data1"]

    # id prevails over path
    with pytest.raises(NotFound):
        provider["foo"]
    assert provider["/foo"]["id"] == "/foo"

    # id prevails over path
    with pytest.raises(NotFound):
        provider["foo/bar"]
    assert provider["/foo/bar"]["id"] == "/foo/bar"


@pytest.mark.parametrize(
    "prefix, uri",
    [
        ("cur:config:", "cur:config:first.data1"),
        ("cur:config", "cur:config:first.data1"),
        ("http://example.com/schemas/", "http://example.com/schemas/first.data1#"),
        ("http://example.com/schemas", "http://example.com/schemas/first.data1#"),
    ],
)
def test_fs_provider_prefix_separator(prefix, uri):
    # issue #17: a prefix without its separator still reaches the documents
    provider = FilesystemProvider(directory=fixture_dir, prefix=prefix)
    assert provider[uri] == provider.data["first.data1"]
    assert uri.rstrip("#") + "#" in set(provider)
