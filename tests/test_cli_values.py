"""
tests.test_cli_values
~~~~~~~~~~~~~~~~~~~~~

The CLI takes every JSON value, falsy ones included.
"""

import json

import pytest

from jsonspec import cli


def run(command, *argv):
    cmd = command()
    return cmd.run(cmd.parse_args(list(argv)))


@pytest.mark.parametrize("fragment", ["0", "false", "{}", "[]", '""', "null"])
def test_add_takes_a_falsy_fragment(fragment):
    out = run(
        cli.AddCommand,
        "#/a",
        "--fragment-json",
        fragment,
        "--document-json",
        '{"b": 1}',
    )
    assert json.loads(out) == {"b": 1, "a": json.loads(fragment)}


@pytest.mark.parametrize("document", ["{}", "[]", "0", '""'])
def test_a_falsy_document_is_the_document(document):
    out = run(cli.ValidateCommand, "--schema-json", "{}", "--document-json", document)
    assert json.loads(out) == json.loads(document)


def test_a_falsy_schema_is_the_schema():
    assert (
        json.loads(
            run(
                cli.ValidateCommand,
                "--schema-json",
                '{"type": "array"}',
                "--document-json",
                "[]",
            )
        )
        == []
    )


def test_check_a_falsy_value():
    with pytest.raises(Exception, match="does not validate"):
        run(
            cli.CheckCommand,
            "#/a",
            "--fragment-json",
            "0",
            "--document-json",
            '{"a": null}',
        )
    assert (
        run(
            cli.CheckCommand,
            "#/a",
            "--fragment-json",
            "0",
            "--document-json",
            '{"a": 0}',
        )
        == "It validates"
    )


def test_pointers_are_uri_fragments():
    out = run(cli.ExtractCommand, "#/c%25d", "--document-json", '{"c%d": 1}')
    assert json.loads(out) == 1


def test_a_failed_extract_says_so():
    with pytest.raises(Exception) as error:
        run(cli.ExtractCommand, "#/missing", "--document-json", '{"secret": 1}')
    assert str(error.value) == "#/missing does not match"


def test_copy_needs_a_target_and_takes_the_root():
    with pytest.raises(Exception, match="target is required"):
        run(cli.CopyCommand, "#/a", "--document-json", '{"a": 1}')
    with pytest.raises(Exception):
        # the root can't take a copy of one of its members and stay itself
        run(cli.MoveCommand, "#", "-t", "#/x", "--document-json", '{"a": 1}')
    assert json.loads(
        run(cli.CopyCommand, "#/a", "-t", "#", "--document-json", '{"a": {"b": 1}}')
    ) == {"b": 1}


def test_validate_follows_relative_refs_from_the_schema_file(tmp_path, monkeypatch):
    (tmp_path / "defs.json").write_text(
        json.dumps({"positive": {"type": "integer", "minimum": 1}})
    )
    (tmp_path / "main.json").write_text(json.dumps({"$ref": "defs.json#/positive"}))
    monkeypatch.chdir(tmp_path.parent)
    schema = str(tmp_path / "main.json")
    assert (
        json.loads(
            run(cli.ValidateCommand, "--schema-file", schema, "--document-json", "3")
        )
        == 3
    )
    with pytest.raises(Exception, match="does not validate"):
        run(cli.ValidateCommand, "--schema-file", schema, "--document-json", "0")


@pytest.mark.parametrize(
    "argv, expected",
    [
        (["extract", "#", "--document-json", "null"], None),
        (
            ["add", "#/a", "--fragment-json", "null", "--document-json", "{}"],
            {"a": None},
        ),
        (
            [
                "validate",
                "--schema-json",
                '{"type": "null"}',
                "--document-json",
                "null",
            ],
            None,
        ),
    ],
)
def test_null_is_a_value_not_an_absence(argv, expected):
    import subprocess
    import sys

    out = subprocess.run(
        [sys.executable, "-m", "jsonspec.cli", *argv],
        input='{"piped": true}',
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert json.loads(out) == expected
