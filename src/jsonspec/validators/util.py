"""
jsonspec.validators.util
~~~~~~~~~~~~~~~~~~~~~~~~

"""

import ipaddress
import logging
import re
import time
from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from datetime import date, datetime, timedelta, tzinfo
from decimal import Decimal

from .ecma import ecma_regex
from .exceptions import ValidationError
from .scopes import join_uri

__all__ = []

number_types = (int, float, Decimal)

logger = logging.getLogger(__name__)

HOSTNAME_TOKENS = re.compile(r"(?!-)[a-z0-9-]{1,63}(?<!-)\Z", re.IGNORECASE | re.ASCII)
# RFC 5322, section 3.4.1 addr-spec, in ASCII: a non-ASCII address is an
# idn-email, a format draft 7 brought
_ATEXT = "[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]"
_DOT_ATOM = "{0}+(?:\\.{0}+)*".format(_ATEXT)
_QUOTED = r'"(?:[\x20\x21\x23-\x5b\x5d-\x7e]|\\[\x20-\x7e])*"'
_LABEL = "[A-Za-z0-9-]+"
EMAIL = re.compile(
    "(?:{0}|{1})@(?:{2}(?:\\.{2})*|\\[[\x21-\x5a\x5e-\x7e]*\\])\\Z".format(
        _DOT_ATOM, _QUOTED, _LABEL
    )
)

# RFC 3339, section 5.6
_DATE = r"(?P<year>[0-9]{4})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})"
_TIME = r"(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):(?P<second>[0-9]{2})"
_OFFSET = (
    r"(?:[Zz]|(?P<sign>[+-])(?P<offset_hour>[0-9]{2}):(?P<offset_minute>[0-9]{2}))"
)
FULL_DATE = re.compile(_DATE + r"\Z")
PARTIAL_TIME = re.compile(_TIME + r"\Z")
DATE_TIME = re.compile(_DATE + "[Tt]" + _TIME + r"(?:\.[0-9]+)?" + _OFFSET + r"\Z")
UTC_DATE_TIME = re.compile(_DATE + "[Tt]" + _TIME + r"(?:\.[0-9]+)?[Zz]\Z")

# RFC 3986, appendix A
_PCT = "%[0-9A-Fa-f]{2}"
_UNRESERVED_SUB = r"A-Za-z0-9._~!$&'()*+,;=\-"
_PCHAR = "(?:[" + _UNRESERVED_SUB + ":@]|" + _PCT + ")"
URI = re.compile(
    r"[A-Za-z][A-Za-z0-9+.-]*:"
    r"(?://"
    # authority: [ userinfo "@" ] host [ ":" port ]
    r"(?:(?:[" + _UNRESERVED_SUB + ":]|" + _PCT + ")*@)?"
    r"(?:\[(?P<literal>[^\[\]/?#@]*)\]|(?:[" + _UNRESERVED_SUB + "]|" + _PCT + ")*)"
    r"(?::[0-9]*)?"
    r"(?:/" + _PCHAR + "*)*"
    # or a path with no authority
    r"|/?(?:" + _PCHAR + "+(?:/" + _PCHAR + "*)*)?)"
    r"(?:\?(?:" + _PCHAR + "|[/?])*)?"
    r"(?:#(?:" + _PCHAR + r"|[/?])*)?\Z"
)
# IPvFuture = "v" 1*HEXDIG "." 1*( unreserved / sub-delims / ":" )
IP_FUTURE = re.compile(r"[vV][0-9A-Fa-f]+\.[" + _UNRESERVED_SUB + r":]+\Z")

CSS_COLORS = set(
    [
        "aliceblue",
        "antiquewhite",
        "aqua",
        "aquamarine",
        "azure",
        "beige",
        "bisque",
        "black",
        "blanchedalmond",
        "blue",
        "blueviolet",
        "brown",
        "burlywood",
        "cadetblue",
        "chartreuse",
        "chocolate",
        "coral",
        "cornflowerblue",
        "cornsilk",
        "crimson",
        "darkblue",
        "darkcyan",
        "darkgoldenrod",
        "darkgray",
        "darkgreen",
        "darkkhaki",
        "darkmagenta",
        "darkolivegreen",
        "darkorange",
        "darkorchid",
        "darkred",
        "darksalmon",
        "darkseagreen",
        "darkslateblue",
        "darkslategray",
        "darkturquoise",
        "darkviolet",
        "deeppink",
        "deepskyblue",
        "dimgray",
        "dodgerblue",
        "feldspar",
        "firebrick",
        "floralwhite",
        "forestgreen",
        "fuchsia",
        "gainsboro",
        "ghostwhite",
        "gold",
        "goldenrod",
        "gray",
        "green",
        "greenyellow",
        "honeydew",
        "hotpink",
        "indianred",
        "indigo",
        "ivory",
        "khaki",
        "lavender",
        "lavenderblush",
        "lawngreen",
        "lemonchiffon",
        "lightblue",
        "lightcoral",
        "lightcyan",
        "lightgoldenrodyellow",
        "lightgreen",
        "lightgrey",
        "lightpink",
        "lightsalmon",
        "lightseagreen",
        "lightskyblue",
        "lightslateblue",
        "lightslategray",
        "lightsteelblue",
        "lightyellow",
        "lime",
        "limegreen",
        "linen",
        "maroon",
        "mediumaquamarine",
        "mediumblue",
        "mediumorchid",
        "mediumpurple",
        "mediumseagreen",
        "mediumslateblue",
        "mediumspringgreen",
        "mediumturquoise",
        "mediumvioletred",
        "midnightblue",
        "mintcream",
        "mistyrose",
        "moccasin",
        "navajowhite",
        "navy",
        "oldlace",
        "olive",
        "olivedrab",
        "orange",
        "orangered",
        "orchid",
        "palegoldenrod",
        "palegreen",
        "paleturquoise",
        "palevioletred",
        "papayawhip",
        "peachpuff",
        "peru",
        "pink",
        "plum",
        "powderblue",
        "purple",
        "red",
        "rosybrown",
        "royalblue",
        "saddlebrown",
        "salmon",
        "sandybrown",
        "seagreen",
        "seashell",
        "sienna",
        "silver",
        "skyblue",
        "slateblue",
        "slategray",
        "snow",
        "springgreen",
        "steelblue",
        "tan",
        "teal",
        "thistle",
        "tomato",
        "turquoise",
        "violetred",
        "wheat",
        "white",
        "whitesmoke",
        "yellow",
        "yellowgreen",
    ]
)


def ref_uri(scope, ref):
    """Resolve ``ref`` against ``scope``.

    The JSON pointer in its fragment stays percent-encoded (RFC 6901,
    section 6): DocumentPointer decodes it.
    """
    return join_uri(scope, ref)


def json_key(obj):
    """A hashable key under which equal JSON values, and only those, meet.

    Unlike Python, JSON tells ``true`` from ``1`` and ``false`` from ``0``,
    holds ``1`` and ``1.0`` equal, and ignores the order of object members.
    """
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return (type(obj).__name__, obj)
    if isinstance(obj, (int, float, Decimal)):
        if obj == obj and obj not in (float("inf"), float("-inf")) and obj == int(obj):
            obj = int(obj)
        return ("number", obj)
    if isinstance(obj, Mapping):
        return (
            "object",
            frozenset((key, json_key(value)) for key, value in obj.items()),
        )
    if isinstance(obj, Sequence):
        return ("array", tuple(json_key(element) for element in obj))
    return (type(obj).__name__, obj)


def merge_defaults(obj, filled):
    """Fill into ``obj`` the members ``filled`` has and ``obj`` lacks.

    ``filled`` is ``obj`` as a subschema returned it, its defaults filled
    in. The members ``obj`` already has keep their value.
    """
    if isinstance(obj, MutableMapping) and isinstance(filled, Mapping):
        for key, value in filled.items():
            if key not in obj:
                obj[key] = value
            else:
                obj[key] = merge_defaults(obj[key], value)
    elif (
        isinstance(obj, MutableSequence)
        and isinstance(filled, Sequence)
        and not isinstance(filled, str)
        and len(obj) == len(filled)
    ):
        for i, value in enumerate(filled):
            obj[i] = merge_defaults(obj[i], value)
    return obj


def uncamel(name):
    """converts camelcase to underscore
    >>> uncamel('fooBar')
    'foo_bar'
    >>> uncamel('FooBar')
    'foo_bar'
    >>> uncamel('_fooBar')
    '_foo_bar'
    >>> uncamel('_FooBar')
    '__foo_bar'
    """
    response, name = name[0].lower(), name[1:]
    for n in name:
        if n.isupper():
            response += "_" + n.lower()
        else:
            response += n
    return response


class offset(tzinfo):
    def __init__(self, value):
        self.value = value

    def utcoffset(self, dt):
        hours, minutes = self.value.split(":", 1)
        return timedelta(hours=int(hours), minutes=int(minutes))

    def tzname(self, dt):
        return "{}".format(self.value)


def rfc3339_to_datetime(data):
    """convert a rfc3339 date representation into a Python datetime"""
    try:
        ts = time.strptime(data, "%Y-%m-%d")
        return date(*ts[:3])
    except ValueError:
        pass

    try:
        dt, _, tz = data.partition("Z")
        if tz:
            tz = offset(tz)
        else:
            tz = offset("00:00")
        if "." in dt and dt.rsplit(".", 1)[-1].isdigit():
            ts = time.strptime(dt, "%Y-%m-%dT%H:%M:%S.%f")
        else:
            ts = time.strptime(dt, "%Y-%m-%dT%H:%M:%S")
        return datetime(*ts[:6], tzinfo=tz)
    except ValueError:
        raise ValueError(
            "date-time {!r} is not a valid rfc3339 date representation".format(data)
        )  # noqa


def validate_css_color(obj):
    color = obj.lower()
    if len(color) == 7 and re.match("^#[0-9a-f]{6}$", color):
        return obj
    elif len(color) == 4 and re.match("^#[0-9a-f]{3}$", color):
        return obj
    elif color not in CSS_COLORS:
        raise ValidationError("Not a css color {!r}".format(obj))
    return obj


def _match(pattern, obj):
    return pattern.match(obj) if isinstance(obj, str) else None


def _valid_date(match):
    try:
        date(int(match["year"]), int(match["month"]), int(match["day"]))
    except ValueError:
        return False
    return True


def _valid_time(match):
    """Tells if the time of ``match`` exists, leap seconds included."""
    hour, minute, second = (
        int(match["hour"]),
        int(match["minute"]),
        int(match["second"]),
    )
    offset = 0
    if match.re.groupindex.get("sign") and match["sign"]:
        offset_hour, offset_minute = (
            int(match["offset_hour"]),
            int(match["offset_minute"]),
        )
        if offset_hour > 23 or offset_minute > 59:
            return False
        offset = (offset_hour * 60 + offset_minute) * (
            1 if match["sign"] == "+" else -1
        )
    if hour > 23 or minute > 59 or second > 60:
        return False
    if second == 60:
        # a leap second ends a UTC day
        return (hour * 60 + minute - offset) % (24 * 60) == 23 * 60 + 59
    return True


def validate_rfc3339_datetime(obj):
    match = _match(DATE_TIME, obj)
    if not (match and _valid_date(match) and _valid_time(match)):
        raise ValidationError("{!r} is not a valid datetime".format(obj), obj)
    return obj


def validate_utc_datetime(obj):
    match = _match(UTC_DATE_TIME, obj)
    if not (match and _valid_date(match) and _valid_time(match)):
        raise ValidationError("{!r} is not a valid datetime".format(obj), obj)
    return obj


def validate_utc_date(obj):
    match = _match(FULL_DATE, obj)
    if not (match and _valid_date(match)):
        raise ValidationError("{!r} is not a valid date".format(obj), obj)
    return obj


def validate_utc_time(obj):
    match = _match(PARTIAL_TIME, obj)
    if not (match and _valid_time(match) and match["second"] != "60"):
        raise ValidationError("{!r} is not a valid time".format(obj), obj)
    return obj


def validate_utc_millisec(obj):
    try:
        if not isinstance(obj, number_types):
            raise TypeError
        datetime.fromtimestamp(obj / 1000)
    except (TypeError, ValueError):
        raise ValidationError("{!r} is not a valid utc millis".format(obj), obj)
    return obj


def validate_email(obj):
    if not _match(EMAIL, obj):
        raise ValidationError("{!r} is not a valid email".format(obj), obj)
    return obj


def validate_hostname(obj):
    try:
        host = obj
        if not host or len(host) > 255:
            raise ValueError
        tokens = host.split(".")
        if not all(HOSTNAME_TOKENS.match(x) for x in tokens):
            raise ValueError
        if tokens[-1].isdigit():
            # a top-level label is never all digits (RFC 3696, section 2)
            raise ValueError
    except (TypeError, ValueError):
        raise ValidationError("{!r} is not a valid hostname".format(obj))
    return obj


def validate_ipv4(obj):
    try:
        obj = str(obj)
        ipaddress.IPv4Address(obj)
    except (ipaddress.AddressValueError, ipaddress.NetmaskValueError):
        raise ValidationError("{!r} does not appear to be an IPv4 address".format(obj))
    return obj


def validate_ipv6(obj):
    try:
        obj = str(obj)
        if "%" in obj:
            # a zone id qualifies an address, it is not part of it
            raise ipaddress.AddressValueError(obj)
        ipaddress.IPv6Address(obj)
    except (ipaddress.AddressValueError, ipaddress.NetmaskValueError):
        raise ValidationError("{!r} does not appear to be an IPv6 address".format(obj))
    return obj


def validate_regex(obj):
    try:
        ecma_regex(obj)
    except re.error as error:
        # ECMA 262 allows it; only Python's re cannot run it
        if "look-behind requires fixed-width pattern" not in str(error):
            raise ValidationError("{!r} is not a regex".format(obj), obj) from error
    except TypeError as error:
        raise ValidationError("{!r} is not a regex".format(obj), obj) from error
    return obj


def validate_uri(obj):
    match = _match(URI, obj)
    literal = match and match["literal"]
    if not match or (
        literal is not None and not IP_FUTURE.match(literal) and not _ipv6(literal)
    ):
        raise ValidationError("{!r} is not an uri".format(obj), obj)
    return obj


def _ipv6(text):
    try:
        ipaddress.IPv6Address(text)
    except ValueError:
        return False
    # a scope (RFC 4007) is no part of a URI's IP-literal
    return "%" not in text
