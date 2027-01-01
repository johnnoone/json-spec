"""
tests.test_formats
~~~~~~~~~~~~~~~~~~

The format validators follow the RFCs they name.
"""

import pytest

from jsonspec.validators.exceptions import ValidationError
from jsonspec.validators.util import (
    validate_email,
    validate_hostname,
    validate_ipv6,
    validate_rfc3339_datetime,
    validate_uri,
    validate_utc_date,
    validate_utc_datetime,
    validate_utc_time,
)

CASES = {
    validate_rfc3339_datetime: (
        [
            "1963-06-19T08:30:06.283185Z",
            "1963-06-19t08:30:06.283185z",
            "1937-01-01T12:00:27.87+00:20",
            "1990-12-31T15:59:50.123-08:00",
            "1998-12-31T23:59:60Z",
            "1998-12-31T15:59:60.123-08:00",
            "2000-02-29T00:00:00Z",
        ],
        [
            "1963-6-19T08:30:06.283185Z",
            "1963-06-1T08:30:06.283185Z",
            "1963-06-1\u09eaT00:00:00Z",
            "1963-06-11T0\u09ea:00:00Z",
            "1998-12-31T22:59:60Z",
            "1998-12-31T23:58:60Z",
            "1990-02-31T15:59:59.123-08:00",
            "1990-12-31T15:59:59-24:00",
            "1963-06-19T08:30:06",
            "1963-06-19",
            "1985-04-12T23:20:50.52Z+01:30",
            "2001-02-29T00:00:00Z",
            "",
            42,
        ],
    ),
    validate_utc_datetime: (
        ["1985-04-12T23:20:50Z", "1985-04-12t23:20:50.12z"],
        [
            "1963-6-19T08:30:06Z",
            "1963-06-1T08:30:06Z",
            "1963-06-19T08:30:06+01:00",
            "1963-06-1\u09eaT00:00:00Z",
            "1985-04-12T25:20:50Z",
        ],
    ),
    validate_utc_date: (
        ["2015-12-12", "2020-02-29"],
        ["1998-1-20", "1998-01-1", "1998-02-30", "2015-12-1\u09ea", "15679", 15679],
    ),
    validate_utc_time: (
        ["12:12:12", "00:00:00", "23:59:59"],
        ["1:12:12", "12:1:12", "24:00:00", "12:60:00", "1\u09ea:12:12", 15679],
    ),
    validate_email: (
        ["nobody@example.com", "te.st@example.com", '"te..st"@example.com'],
        [".test@example.com", "test.@example.com", "te..st@example.com"],
    ),
    validate_hostname: (
        ["hostnam3", "example.com", "a1.example.com", "xn--4gbwdl.xn--wgbh1c"],
        ["", "127.0.0.1", "ex\u09eample.com", "\u212aelvin.com", "a_b.com"],
    ),
    validate_ipv6: (
        ["::1", "fe80::a"],
        ["fe80::a%eth1", "fe80::a%1"],
    ),
    validate_uri: (
        [
            "http://foo.bar/?baz=qux#quux",
            "urn:oasis:names:specification:docbook:dtd:xml:4.1.2",
            "ldap://[2001:db8::7]/c=GB?objectClass?one",
            "http://foo.bar/?q=Test%20URL-encoded%20stuff",
            "tel:+1-816-555-1212",
        ],
        [
            "http:// shouldfail.com",
            ":// should fail",
            "bar,baz:foo",
            "//foo.bar",
            "http://a/%zz",
        ],
    ),
}


@pytest.mark.parametrize(
    "validator, value",
    [(v, value) for v, (valid, _) in CASES.items() for value in valid],
    ids=lambda x: getattr(x, "__name__", repr(x)),
)
def test_valid(validator, value):
    assert validator(value) == value


@pytest.mark.parametrize(
    "validator, value",
    [(v, value) for v, (_, invalid) in CASES.items() for value in invalid],
    ids=lambda x: getattr(x, "__name__", repr(x)),
)
def test_invalid(validator, value):
    with pytest.raises(ValidationError):
        validator(value)


@pytest.mark.parametrize(
    "address",
    [
        "a@b.c@d.e",
        "a b@c.d",
        "a@b c.d",
        "a@",
        "@b.c",
        "a@b.c\n",
        "a(b)@c.d",
        "a@b!c.d",
        'a"b@c.d',
        # email is ASCII: non-ASCII is idn-email, which came with draft 7
        "j\xf6rg@b\xfccher.de",
        "a@\xe9.org",
        '"test\\\xa9"@iana.org',
        "a\tb@iana.org",
        "\x7f@iana.org",
        "test@iana.org.",
        "test@[1.2.3.4",
    ],
)
def test_more_invalid_emails(address):
    with pytest.raises(ValidationError):
        validate_email(address)


@pytest.mark.parametrize(
    "address",
    [
        "a@b.c",
        "first.last+tag@example.com",
        '"a b"@c.d',
        '"a\\"b"@c.d',
        "a@[192.0.2.1]",
        "test@io",
        '" "@iana.org',
        '""@iana.org',
        "a@[IPv6:::1]",
    ],
)
def test_more_valid_emails(address):
    assert validate_email(address) == address


@pytest.mark.parametrize(
    "uri",
    [
        "http://a/#a#b",
        "http://a/b#c d",
        "http://a/b?c#[d]",
        "http://example.com:abc/path",
        "http:/[::1]",
        "http://a/[b]",
        "http://a/?[b]",
        "http://2001:0db8:85a3:0000:0000:8a2e:0370:7334",
        "http://[::ffff:01.2.3.4]",
        "http://[::1",
        "http://[g::1]/",
        "https://[@example.org/test.txt",
        "http://a@b@c/",
    ],
)
def test_more_invalid_uris(uri):
    with pytest.raises(ValidationError):
        validate_uri(uri)


@pytest.mark.parametrize(
    "uri",
    [
        "http://[::1]/a?b=c#d/e?f",
        "urn:isbn:0451450523",
        "http://a/#",
        "http://[::1]:8080/",
        "http://user@[::1]/",
        "http://example.com:/",
        "http://[v1.fe:80]/",
        "http://-.~_!$&'()*+,;=:%40:80%2f::::::@example.com",
        "ldap://[2001:db8::7]/c=GB?objectClass?one",
        "file:///etc/hosts",
        "mailto:a@b.c",
        "http://999.999.999.999/",
    ],
)
def test_more_valid_uris(uri):
    assert validate_uri(uri) == uri


def test_draft3_date_time_takes_an_offset():
    # draft 3 recommends UTC; the current suite takes any RFC 3339 offset
    from jsonspec.validators import load

    validator = load(
        {"format": "date-time"}, spec="http://json-schema.org/draft-03/schema#"
    )
    for value in ("1990-12-31T15:59:50.123-08:00", "1963-06-19T08:30:06Z"):
        assert validator.validate(value) == value
    with pytest.raises(ValidationError):
        validator.validate("1990-12-31T15:59:59-24:00")
