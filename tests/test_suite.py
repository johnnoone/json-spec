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

# Cases jsonspec does not pass yet, by (draft, file, group, test).
# The marks are strict: a case that starts passing fails the run until it
# leaves this table.
REGEX = "patterns follow Python re, not ECMA 262"

# fmt: off
KNOWN_FAILURES = {
    # patterns follow Python re, not ECMA 262
    ('draft3', 'optional/ecmascript-regex.json', 'ECMA 262 regex dialect recognition', '[^] is a valid regex'): REGEX,
    ('draft3', 'optional/ecmascript-regex.json', 'ECMA 262 regex dialect recognition', 'ECMA 262 has no support for lookbehind'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 regex escapes control codes with \\c and upper letter', 'does not match'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 regex escapes control codes with \\c and upper letter', 'matches'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 regex escapes control codes with \\c and lower letter', 'does not match'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 regex escapes control codes with \\c and lower letter', 'matches'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\d matches ascii digits only', 'NKO DIGIT ZERO does not match (unlike e.g. Python)'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\d matches ascii digits only', 'NKO DIGIT ZERO (as \\u escape) does not match'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\D matches everything but ascii digits', 'NKO DIGIT ZERO matches (unlike e.g. Python)'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\D matches everything but ascii digits', 'NKO DIGIT ZERO (as \\u escape) matches'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\w matches ascii letters only', 'latin-1 e-acute does not match (unlike e.g. Python)'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\W matches everything but ascii letters', 'latin-1 e-acute matches (unlike e.g. Python)'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\s matches whitespace', 'zero-width whitespace matches'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'ECMA 262 \\S matches everything but whitespace', 'zero-width whitespace does not match'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with pattern', 'ascii character in json string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with pattern', 'literal unicode character in json string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with pattern', 'unicode character in hex format in string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with pattern', 'unicode matching is case-sensitive'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', '\\w in patterns matches [A-Za-z0-9_], not unicode letters', 'literal unicode character in json string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', '\\w in patterns matches [A-Za-z0-9_], not unicode letters', 'unicode character in hex format in string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', '\\d in pattern matches [0-9], not unicode digits', 'non-ascii digits (BENGALI DIGIT FOUR, BENGALI DIGIT TWO)'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'pattern with non-ASCII digits', 'ascii digits'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'pattern with non-ASCII digits', 'ascii non-digits'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'pattern with non-ASCII digits', 'non-ascii digits (BENGALI DIGIT FOUR, BENGALI DIGIT TWO)'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with patternProperties', 'ascii character in json string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with patternProperties', 'literal unicode character in json string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with patternProperties', 'unicode character in hex format in string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patterns always use unicode semantics with patternProperties', 'unicode matching is case-sensitive'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', '\\w in patternProperties matches [A-Za-z0-9_], not unicode letters', 'literal unicode character in json string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', '\\w in patternProperties matches [A-Za-z0-9_], not unicode letters', 'unicode character in hex format in string'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', '\\d in patternProperties matches [0-9], not unicode digits', 'non-ascii digits (BENGALI DIGIT FOUR, BENGALI DIGIT TWO)'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patternProperties with non-ASCII digits', 'ascii digits'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patternProperties with non-ASCII digits', 'ascii non-digits'): REGEX,
    ('draft4', 'optional/ecmascript-regex.json', 'patternProperties with non-ASCII digits', 'non-ascii digits (BENGALI DIGIT FOUR, BENGALI DIGIT TWO)'): REGEX,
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
