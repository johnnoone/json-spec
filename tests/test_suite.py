"""
tests.test_suite
~~~~~~~~~~~~~~~~

Test draft-03 and draft-04 against the `JSON-Schema-Test-Suite`_.

.. _`JSON-Schema-Test-Suite`: https://github.com/json-schema-org/JSON-Schema-Test-Suite
"""

import json
import os
from pathlib import Path

import pytest

from jsonspec.reference.providers import ProxyProvider, SpecProvider
from jsonspec.validators import ValidationError, load

SUITE = Path(__file__).parent / "suite"
SPECS = {
    "draft3": "http://json-schema.org/draft-03/schema#",
    "draft4": "http://json-schema.org/draft-04/schema#",
}

# Cases jsonspec does not pass yet, as {(draft, file, group, test): reason}.
# jsonspec passes every case today; the marks are strict, so a case listed
# here that starts passing fails the run until it leaves the table.
LOOKBEHIND = "the current suite takes lookbehind as ECMA 262 for every draft"

# fmt: off
KNOWN_FAILURES = {
    ("draft3", "optional/ecmascript-regex.json", "ECMA 262 regex dialect recognition", "ECMA 262 has no support for lookbehind"): LOOKBEHIND,
}
# fmt: on


def _documents(path):
    if not path.is_dir():
        raise RuntimeError(f"{path} is missing: run `git submodule update --init`")
    for filepath in sorted(path.glob("**/*.json")):
        yield filepath.relative_to(path).as_posix(), json.loads(filepath.read_text())


provider = ProxyProvider(SpecProvider())
for src, data in _documents(SUITE / "remotes"):
    provider[os.path.join("http://localhost:1234", src)] = data


def cases():
    for draft in SPECS:
        for src, groups in _documents(SUITE / "tests" / draft):
            for group in groups:
                for test in group["tests"]:
                    key = (draft, src, group["description"], test["description"])
                    reason = KNOWN_FAILURES.get(key)
                    marks = (
                        [pytest.mark.xfail(strict=True, reason=reason)]
                        if reason
                        else []
                    )
                    yield pytest.param(
                        draft,
                        group["schema"],
                        test["data"],
                        test["valid"],
                        id=f"{draft}/{src}::{group['description']}::{test['description']}",
                        marks=marks,
                    )


@pytest.mark.parametrize("draft, schema, data, valid", list(cases()))
def test_suite(draft, schema, data, valid):
    validator = load(schema, provider=provider, spec=SPECS[draft])
    if valid:
        validator.validate(data)
    else:
        with pytest.raises(ValidationError):
            validator.validate(data)
