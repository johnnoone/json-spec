"""
tests.test_suite
~~~~~~~~~~~~~~~~

Test draft-03 and draft-04 against the `JSON-Schema-Test-Suite`_.

The suite holds one set of test cases for every dialect; a case's
``compatibility`` says which dialects it applies to.

.. _`JSON-Schema-Test-Suite`: https://github.com/json-schema-org/JSON-Schema-Test-Suite
"""

import json
from decimal import Decimal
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
KNOWN_FAILURES = {}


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
            # bignum is about decimals a float cannot hold: Python reads
            # them exactly with parse_float=Decimal
            parse_float = Decimal if name == "optional/bignum.json" else float
            yield name, json.loads(path.read_text(), parse_float=parse_float)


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
