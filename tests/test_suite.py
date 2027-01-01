"""
tests.test_suite
~~~~~~~~~~~~~~~~

Test draft-03 and draft-04 against the `JSON-Schema-Test-Suite`_.

The suite holds one set of test cases for every dialect; a case's
``compatibility`` says which dialects it applies to.

.. _`JSON-Schema-Test-Suite`: https://github.com/json-schema-org/JSON-Schema-Test-Suite
"""

import json
from pathlib import Path

import pytest

from jsonspec.reference.providers import ProxyProvider, SpecProvider
from jsonspec.validators import ValidationError, load

SUITE = Path(__file__).parent / "suite" / "validation" / "tests"
SPECS = {
    "draft3": (3, "http://json-schema.org/draft-03/schema#"),
    "draft4": (4, "http://json-schema.org/draft-04/schema#"),
}

# Cases jsonspec does not pass yet, as {(draft, file, case, test): reason}.
# The marks are strict: a case listed here that starts passing fails the
# run until it leaves the table.
BIGNUM = "Python reads JSON numbers as floats: distinct decimals collapse"
DRAFT3_DATE_TIME = "draft-03 date-time takes UTC only"
EMAIL = "email takes non-ASCII and wants a dotted domain"
HOSTNAME = "hostname takes a trailing dot"
URI = "uri takes any port, brackets in a path and a bare IPv6 host"

# fmt: off
KNOWN_FAILURES = {
    ('draft3', 'format-date-time.json', 'validation of date-time strings', 'a valid date-time string with plus offset'): DRAFT3_DATE_TIME,
    ('draft3', 'format-date-time.json', 'validation of date-time strings', 'a valid date-time string with minus offset'): DRAFT3_DATE_TIME,
    ('draft3', 'format-date-time.json', 'validation of date-time strings', 'a valid date-time with a leap second, with minus offset'): DRAFT3_DATE_TIME,
    ('draft3', 'format-email.json', 'validation of e-mail addresses', 'a non-ASCII character in the local part is not valid'): EMAIL,
    ('draft3', 'format-email.json', 'validation of e-mail addresses', 'a non-ASCII character in the domain is not valid'): EMAIL,
    ('draft3', 'format-email.json', 'validation of e-mail addresses', 'a non-ASCII character in a quoted pair is not valid'): EMAIL,
    ('draft3', 'format-email.json', 'validation of e-mail addresses', 'a single-label domain is valid'): EMAIL,
    ('draft4', 'format-email.json', 'validation of e-mail addresses', 'a non-ASCII character in the local part is not valid'): EMAIL,
    ('draft4', 'format-email.json', 'validation of e-mail addresses', 'a non-ASCII character in the domain is not valid'): EMAIL,
    ('draft4', 'format-email.json', 'validation of e-mail addresses', 'a non-ASCII character in a quoted pair is not valid'): EMAIL,
    ('draft4', 'format-email.json', 'validation of e-mail addresses', 'a single-label domain is valid'): EMAIL,
    ('draft3', 'format-host-name.json', 'validation of host names', 'trailing dot'): HOSTNAME,
    ('draft4', 'format-hostname.json', 'validation of host names', 'trailing dot'): HOSTNAME,
    ('draft3', 'format-uri.json', 'validation of URIs', 'non-numeric port is invalid'): URI,
    ('draft3', 'format-uri.json', 'validation of URIs', 'square brackets are not allowed in a path segment'): URI,
    ('draft3', 'format-uri.json', 'validation of URIs', 'an IPv6 address without enclosing brackets is invalid'): URI,
    ('draft4', 'format-uri.json', 'validation of URIs', 'non-numeric port is invalid'): URI,
    ('draft4', 'format-uri.json', 'validation of URIs', 'square brackets are not allowed in a path segment'): URI,
    ('draft4', 'format-uri.json', 'validation of URIs', 'an IPv6 address without enclosing brackets is invalid'): URI,
    ('draft3', 'optional/bignum.json', 'float comparison with high precision (boolean)', 'below the exclusive maximum is valid'): BIGNUM,
    ('draft4', 'optional/bignum.json', 'float comparison with high precision (boolean)', 'below the exclusive maximum is valid'): BIGNUM,
    ('draft3', 'optional/bignum.json', 'float comparison with high precision on negative numbers (boolean)', 'above the exclusive minimum is valid'): BIGNUM,
    ('draft4', 'optional/bignum.json', 'float comparison with high precision on negative numbers (boolean)', 'above the exclusive minimum is valid'): BIGNUM,
    ('draft3', 'optional/bignum.json', 'enum comparison with high precision', 'a slightly smaller decimal is invalid'): BIGNUM,
    ('draft3', 'optional/bignum.json', 'enum comparison with high precision', 'a slightly larger decimal is invalid'): BIGNUM,
    ('draft4', 'optional/bignum.json', 'enum comparison with high precision', 'a slightly smaller decimal is invalid'): BIGNUM,
    ('draft4', 'optional/bignum.json', 'enum comparison with high precision', 'a slightly larger decimal is invalid'): BIGNUM,
    ('draft3', 'optional/bignum.json', 'uniqueItems comparison with high precision', 'distinct high-precision decimals are unique'): BIGNUM,
    ('draft3', 'optional/bignum.json', 'uniqueItems comparison with high precision', 'arrays containing distinct decimals are unique'): BIGNUM,
    ('draft3', 'optional/bignum.json', 'uniqueItems comparison with high precision', 'objects containing distinct decimals are unique'): BIGNUM,
    ('draft4', 'optional/bignum.json', 'uniqueItems comparison with high precision', 'distinct high-precision decimals are unique'): BIGNUM,
    ('draft4', 'optional/bignum.json', 'uniqueItems comparison with high precision', 'arrays containing distinct decimals are unique'): BIGNUM,
    ('draft4', 'optional/bignum.json', 'uniqueItems comparison with high precision', 'objects containing distinct decimals are unique'): BIGNUM,
}
# fmt: on


def compatible(compatibility, version):
    """The suite's isCompatible (validation/README.md)."""
    if not compatibility:
        return True
    valid = True
    for constraint in compatibility.split(","):
        operator = next(op for op in ("<=", "=", "") if constraint.startswith(op))
        release = int(constraint[len(operator) :])
        valid = {
            "": version >= release,
            "<=": version <= release,
            "=": version == release,
        }[operator]
        if version <= release:
            break
    return valid


def _files():
    if not SUITE.is_dir():
        raise RuntimeError(f"{SUITE} is missing: run `git submodule update --init`")
    for path in sorted(SUITE.glob("**/*.json")):
        name = path.relative_to(SUITE).as_posix()
        if not name.startswith("proposals/"):
            yield name, json.loads(path.read_text())


def cases():
    for name, content in _files():
        for case in content["tests"]:
            # jsonspec asserts formats: it is no annotation-only validator
            if "format-annotation" in case.get("tags", []):
                continue
            for draft, (version, spec) in SPECS.items():
                if not compatible(case.get("compatibility"), version):
                    continue
                for test in case["tests"]:
                    key = (draft, name, case["description"], test["description"])
                    reason = KNOWN_FAILURES.get(key)
                    yield pytest.param(
                        spec,
                        case["schema"],
                        case.get("externalSchemas", {}),
                        test["data"],
                        test["valid"],
                        id="{}/{}::{}::{}".format(*key),
                        marks=[pytest.mark.xfail(strict=True, reason=reason)]
                        if reason
                        else [],
                    )


@pytest.mark.parametrize("spec, schema, external, data, valid", list(cases()))
def test_suite(spec, schema, external, data, valid):
    provider = ProxyProvider(SpecProvider())
    for uri, document in external.items():
        provider[uri] = document
    validator = load(schema, provider=provider, spec=spec)
    if valid:
        validator.validate(data)
    else:
        with pytest.raises(ValidationError):
            validator.validate(data)
