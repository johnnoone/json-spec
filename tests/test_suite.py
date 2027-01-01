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
ENUM = "enum compares booleans and numbers as Python does"
UNIQUE = "uniqueItems tells objects apart by key order"
MULTIPLE_OF = "multipleOf crashes when the quotient overflows"
PERCENT = "$ref fragments are not percent-decoded"
IDS = "ids inside a schema are not indexed"
FORMAT_DATE_TIME = "date-time format rejects valid RFC 3339 and accepts invalid"
FORMAT_DATE = "date format accepts non-padded dates"
FORMAT_EMAIL = "email format accepts misplaced dots"
FORMAT_HOSTNAME = "hostname format rejects labels ending with a digit"
FORMAT_IPV6 = "ipv6 format accepts a zone id"
FORMAT_URI = "uri format accepts spaces and bad schemes"
REGEX = "patterns follow Python re, not ECMA 262"
FLOAT_OVERFLOW = "multipleOf does not handle float overflow"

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
    # date-time format rejects valid RFC 3339 and accepts invalid
    ('draft3', 'optional/format/date-time.json', 'validation of date-time strings', 'case-insensitive T and Z'): FORMAT_DATE_TIME,
    ('draft3', 'optional/format/date-time.json', 'validation of date-time strings', 'invalid non-padded month dates'): FORMAT_DATE_TIME,
    ('draft3', 'optional/format/date-time.json', 'validation of date-time strings', 'invalid non-padded day dates'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', 'a valid date-time string with plus offset'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', 'a valid date-time string with minus offset'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', 'a valid date-time with a leap second, UTC'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', 'a valid date-time with a leap second, with minus offset'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', 'case-insensitive T and Z'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', 'invalid non-padded month dates'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', 'invalid non-padded day dates'): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', "invalid non-ASCII '৪' (a Bengali 4) in date portion"): FORMAT_DATE_TIME,
    ('draft4', 'optional/format/date-time.json', 'validation of date-time strings', "invalid non-ASCII '৪' (a Bengali 4) in time portion"): FORMAT_DATE_TIME,
    # date format accepts non-padded dates
    ('draft3', 'optional/format/date.json', 'validation of date strings', 'invalidates non-padded month dates'): FORMAT_DATE,
    ('draft3', 'optional/format/date.json', 'validation of date strings', 'invalidates non-padded day dates'): FORMAT_DATE,
    # email format accepts misplaced dots
    ('draft3', 'optional/format/email.json', 'validation of e-mail addresses', 'dot before local part is not valid'): FORMAT_EMAIL,
    ('draft3', 'optional/format/email.json', 'validation of e-mail addresses', 'dot after local part is not valid'): FORMAT_EMAIL,
    ('draft3', 'optional/format/email.json', 'validation of e-mail addresses', 'two subsequent dots inside local part are not valid'): FORMAT_EMAIL,
    ('draft4', 'optional/format/email.json', 'validation of e-mail addresses', 'dot before local part is not valid'): FORMAT_EMAIL,
    ('draft4', 'optional/format/email.json', 'validation of e-mail addresses', 'dot after local part is not valid'): FORMAT_EMAIL,
    ('draft4', 'optional/format/email.json', 'validation of e-mail addresses', 'two subsequent dots inside local part are not valid'): FORMAT_EMAIL,
    # $ref fragments are not percent-decoded
    ('draft3', 'ref.json', 'escaped pointer ref', 'slash invalid'): PERCENT,
    ('draft3', 'ref.json', 'escaped pointer ref', 'tilde invalid'): PERCENT,
    ('draft3', 'ref.json', 'escaped pointer ref', 'percent invalid'): PERCENT,
    ('draft3', 'ref.json', 'escaped pointer ref', 'slash valid'): PERCENT,
    ('draft3', 'ref.json', 'escaped pointer ref', 'tilde valid'): PERCENT,
    ('draft3', 'ref.json', 'escaped pointer ref', 'percent valid'): PERCENT,
    ('draft4', 'ref.json', 'escaped pointer ref', 'slash invalid'): PERCENT,
    ('draft4', 'ref.json', 'escaped pointer ref', 'tilde invalid'): PERCENT,
    ('draft4', 'ref.json', 'escaped pointer ref', 'percent invalid'): PERCENT,
    ('draft4', 'ref.json', 'escaped pointer ref', 'slash valid'): PERCENT,
    ('draft4', 'ref.json', 'escaped pointer ref', 'tilde valid'): PERCENT,
    ('draft4', 'ref.json', 'escaped pointer ref', 'percent valid'): PERCENT,
    ('draft4', 'ref.json', 'refs with quote', 'object with numbers is valid'): PERCENT,
    ('draft4', 'ref.json', 'refs with quote', 'object with strings is invalid'): PERCENT,
    # ids inside a schema are not indexed
    ('draft3', 'ref.json', '$ref prevents a sibling id from changing the base uri', '$ref resolves to /definitions/base_foo, data does not validate'): IDS,
    ('draft3', 'ref.json', '$ref prevents a sibling id from changing the base uri', '$ref resolves to /definitions/base_foo, data validates'): IDS,
    ('draft4', 'id.json', 'id inside an enum is not a real identifier', 'match $ref to id'): IDS,
    ('draft4', 'id.json', 'id inside an enum is not a real identifier', 'no match on enum or $ref to id'): IDS,
    ('draft4', 'ref.json', '$ref prevents a sibling id from changing the base uri', '$ref resolves to /definitions/base_foo, data does not validate'): IDS,
    ('draft4', 'ref.json', '$ref prevents a sibling id from changing the base uri', '$ref resolves to /definitions/base_foo, data validates'): IDS,
    ('draft4', 'ref.json', 'Recursive references between schemas', 'valid tree'): IDS,
    ('draft4', 'ref.json', 'Recursive references between schemas', 'invalid tree'): IDS,
    ('draft4', 'ref.json', 'Location-independent identifier', 'match'): IDS,
    ('draft4', 'ref.json', 'Location-independent identifier', 'mismatch'): IDS,
    ('draft4', 'ref.json', 'Location-independent identifier with base URI change in subschema', 'match'): IDS,
    ('draft4', 'ref.json', 'Location-independent identifier with base URI change in subschema', 'mismatch'): IDS,
    ('draft4', 'ref.json', 'id must be resolved against nearest parent, not just immediate parent', 'number is valid'): IDS,
    ('draft4', 'ref.json', 'id must be resolved against nearest parent, not just immediate parent', 'non-number is invalid'): IDS,
    ('draft4', 'ref.json', 'id with file URI still resolves pointers - *nix', 'number is valid'): IDS,
    ('draft4', 'ref.json', 'id with file URI still resolves pointers - *nix', 'non-number is invalid'): IDS,
    ('draft4', 'ref.json', 'id with file URI still resolves pointers - windows', 'number is valid'): IDS,
    ('draft4', 'ref.json', 'id with file URI still resolves pointers - windows', 'non-number is invalid'): IDS,
    ('draft4', 'refRemote.json', 'base URI change - change folder', 'number is valid'): IDS,
    ('draft4', 'refRemote.json', 'base URI change - change folder', 'string is invalid'): IDS,
    ('draft4', 'refRemote.json', 'base URI change - change folder in subschema', 'number is valid'): IDS,
    ('draft4', 'refRemote.json', 'base URI change - change folder in subschema', 'string is invalid'): IDS,
    ('draft4', 'refRemote.json', 'Location-independent identifier in remote ref', 'integer is valid'): IDS,
    ('draft4', 'refRemote.json', 'Location-independent identifier in remote ref', 'string is invalid'): IDS,
    # enum compares booleans and numbers as Python does
    ('draft4', 'enum.json', 'enum with false does not match 0', 'integer zero is invalid'): ENUM,
    ('draft4', 'enum.json', 'enum with false does not match 0', 'float zero is invalid'): ENUM,
    ('draft4', 'enum.json', 'enum with true does not match 1', 'integer one is invalid'): ENUM,
    ('draft4', 'enum.json', 'enum with true does not match 1', 'float one is invalid'): ENUM,
    ('draft4', 'enum.json', 'enum with 0 does not match false', 'false is invalid'): ENUM,
    ('draft4', 'enum.json', 'enum with 1 does not match true', 'true is invalid'): ENUM,
    # multipleOf crashes when the quotient overflows
    ('draft4', 'multipleOf.json', 'float division = inf', 'invalid, but naive implementations may raise an overflow error'): MULTIPLE_OF,
    # multipleOf does not handle float overflow
    ('draft4', 'optional/float-overflow.json', 'all integers are multiples of 0.5, if overflow is handled', 'valid if optional overflow handling is implemented'): FLOAT_OVERFLOW,
    # hostname format rejects labels ending with a digit
    ('draft4', 'optional/format/hostname.json', 'validation of host names', 'single label ending with digit'): FORMAT_HOSTNAME,
    # ipv6 format accepts a zone id
    ('draft4', 'optional/format/ipv6.json', 'validation of IPv6 addresses', 'zone id is not a part of ipv6 address'): FORMAT_IPV6,
    # uri format accepts spaces and bad schemes
    ('draft4', 'optional/format/uri.json', 'validation of URIs', 'an invalid URI with spaces'): FORMAT_URI,
    ('draft4', 'optional/format/uri.json', 'validation of URIs', 'an invalid URI with spaces and missing scheme'): FORMAT_URI,
    ('draft4', 'optional/format/uri.json', 'validation of URIs', 'an invalid URI with comma in scheme'): FORMAT_URI,
    # uniqueItems tells objects apart by key order
    ('draft4', 'uniqueItems.json', 'uniqueItems validation', 'property order of array of objects is ignored'): UNIQUE,
    ('draft4', 'uniqueItems.json', 'uniqueItems validation', 'objects are non-unique despite key order'): UNIQUE,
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
