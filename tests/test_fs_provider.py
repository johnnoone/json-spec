"""
tests.tests_provider
~~~~~~~~~~~~~~~~~~~~

"""

import json
from pathlib import Path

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


def _tree(tmp_path, files):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content))
    return tmp_path


@pytest.mark.parametrize("as_path", [False, True])
def test_names_do_not_depend_on_how_the_directory_is_spelled(
    tmp_path, monkeypatch, as_path
):
    _tree(tmp_path, {"fs/foo.json": {"a": 1}, "fs/sub/bar.json": {"b": 2}})
    monkeypatch.chdir(tmp_path)
    directory = Path("./fs") if as_path else "./fs"
    provider = FilesystemProvider(directory, "my:pref")
    assert sorted(provider) == ["my:pref:foo#", "my:pref:sub/bar#"]
    assert provider["my:pref:sub/bar"] == {"b": 2}


def test_an_id_ending_in_a_hash_is_found_both_ways(tmp_path):
    _tree(tmp_path, {"s.json": {"id": "http://x.test/s#", "type": "string"}})
    provider = FilesystemProvider(str(tmp_path))
    assert provider["http://x.test/s#"]["type"] == "string"
    assert provider["http://x.test/s"]["type"] == "string"
    assert list(provider) == ["http://x.test/s#"]


def test_other_json_files_do_not_break_the_provider(tmp_path):
    _tree(
        tmp_path, {"list.json": [1, 2], "draft-x.json": {"c": 3}, "ok.json": {"d": 4}}
    )
    provider = FilesystemProvider(str(tmp_path), "p")
    assert provider["p:ok"] == {"d": 4}
    assert provider["p:list"] == [1, 2]
    assert provider["p:draft-x"] == {"c": 3}


@pytest.mark.parametrize("prefix, name", [("x.", "x.s"), ("x-", "x-s"), ("x_", "x_s")])
def test_a_prefix_ending_in_punctuation_is_kept(tmp_path, prefix, name):
    _tree(tmp_path, {"s.json": {"a": 1}})
    assert FilesystemProvider(str(tmp_path), prefix)[name] == {"a": 1}
