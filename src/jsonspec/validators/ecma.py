"""
jsonspec.validators.ecma
~~~~~~~~~~~~~~~~~~~~~~~~

JSON Schema patterns are ECMA 262 regular expressions. Python's re reads
most of them the same way; this module rewrites the parts it reads
differently:

- ``\\d``, ``\\w`` and their kin are ASCII only, ``\\s`` is ECMA's set;
- ``$`` matches at the very end, not before a final newline;
- ``\\cX`` is a control character;
- ``[^]`` matches any character and ``[]`` none;
- ``\\p{...}`` and ``\\P{...}`` name a Unicode general category;
- groups are named ``(?<name>...)`` and referred to as ``\\k<name>``.
"""

import re
import sys
import unicodedata
from functools import lru_cache

__all__ = ["ecma_regex"]

MAX = sys.maxunicode

DIGIT = [(0x30, 0x39)]
WORD = [(0x30, 0x39), (0x41, 0x5A), (0x5F, 0x5F), (0x61, 0x7A)]
SPACE = [
    (0x09, 0x0D),
    (0x20, 0x20),
    (0xA0, 0xA0),
    (0x1680, 0x1680),
    (0x2000, 0x200A),
    (0x2028, 0x2029),
    (0x202F, 0x202F),
    (0x205F, 0x205F),
    (0x3000, 0x3000),
    (0xFEFF, 0xFEFF),
]
CLASSES = {"d": DIGIT, "w": WORD, "s": SPACE}

#: general category names and aliases ECMA 262 accepts, with "digit"
CATEGORIES = {
    "L": "L",
    "Letter": "L",
    "Lu": "Lu",
    "Uppercase_Letter": "Lu",
    "Ll": "Ll",
    "Lowercase_Letter": "Ll",
    "Lt": "Lt",
    "Titlecase_Letter": "Lt",
    "Lm": "Lm",
    "Modifier_Letter": "Lm",
    "Lo": "Lo",
    "Other_Letter": "Lo",
    "M": "M",
    "Mark": "M",
    "N": "N",
    "Number": "N",
    "Nd": "Nd",
    "Decimal_Number": "Nd",
    "digit": "Nd",
    "Nl": "Nl",
    "Letter_Number": "Nl",
    "No": "No",
    "Other_Number": "No",
    "P": "P",
    "Punctuation": "P",
    "S": "S",
    "Symbol": "S",
    "Z": "Z",
    "Separator": "Z",
    "Zs": "Zs",
    "Space_Separator": "Zs",
}


@lru_cache(maxsize=None)
def _category(name):
    """The code point ranges of a general category, or of its major class."""
    ranges, start = [], None
    for cp in range(MAX + 1):
        inside = unicodedata.category(chr(cp)).startswith(name)
        if inside and start is None:
            start = cp
        elif not inside and start is not None:
            ranges.append((start, cp - 1))
            start = None
    if start is not None:
        ranges.append((start, MAX))
    return ranges


def _complement(ranges):
    output, low = [], 0
    for start, end in sorted(ranges):
        if start > low:
            output.append((low, start - 1))
        low = max(low, end + 1)
    if low <= MAX:
        output.append((low, MAX))
    return output


def _char(cp):
    return "\\U{:08x}".format(cp) if cp > 0xFFFF else "\\u{:04x}".format(cp)


def _ranges(ranges):
    """The body of a character class holding these ranges."""
    return "".join(
        _char(start) if start == end else "{}-{}".format(_char(start), _char(end))
        for start, end in ranges
    )


class _Scanner:
    def __init__(self, pattern):
        self.pattern = pattern
        self.pos = 0

    def error(self, message):
        return re.error(message, self.pattern, self.pos)

    def take(self):
        char = self.pattern[self.pos]
        self.pos += 1
        return char

    def peek(self, offset=0):
        index = self.pos + offset
        return self.pattern[index] if index < len(self.pattern) else ""

    def escape(self):
        """Read the escape after a backslash: the ranges of a class escape,
        or the Python text of any other escape."""
        if self.pos >= len(self.pattern):
            raise self.error("bad escape (end of pattern)")
        char = self.take()
        if char.lower() in CLASSES:
            ranges = CLASSES[char.lower()]
            return ranges if char.islower() else _complement(ranges)
        if char in "pP":
            if self.peek() != "{":
                raise self.error("bad escape \\" + char)
            end = self.pattern.find("}", self.pos)
            if end < 0:
                raise self.error("missing }")
            name = self.pattern[self.pos + 1 : end]
            self.pos = end + 1
            name = (
                name.split("=", 1)[-1]
                if name.startswith(("gc=", "General_Category="))
                else name
            )
            if name not in CATEGORIES:
                raise self.error("unknown property " + name)
            ranges = _category(CATEGORIES[name])
            return ranges if char == "p" else _complement(ranges)
        if char == "c" and self.peek().isascii() and self.peek().isalpha():
            return "\\x{:02x}".format(ord(self.take()) % 32)
        if char == "k" and self.peek() == "<":
            end = self.pattern.find(">", self.pos)
            if end < 0:
                raise self.error("missing >")
            name = self.pattern[self.pos + 1 : end]
            self.pos = end + 1
            return "(?P={})".format(name)
        return "\\" + char

    def klass(self):
        """Read a character class, its opening bracket already read."""
        negated = self.peek() == "^"
        if negated:
            self.take()
        if self.peek() == "]":
            self.take()
            return "[\\s\\S]" if negated else "(?!)"
        body = ""
        while True:
            if self.pos >= len(self.pattern):
                raise self.error("unterminated character set")
            char = self.take()
            if char == "]":
                return "[{}{}]".format("^" if negated else "", body)
            if char == "\\":
                escaped = self.escape()
                body += escaped if isinstance(escaped, str) else _ranges(escaped)
            elif char in "[&~|":
                # not special in ECMA; Python reads some pairs as set operators
                body += "\\" + char
            else:
                body += char

    def translate(self):
        output = ""
        while self.pos < len(self.pattern):
            char = self.take()
            if char == "\\":
                escaped = self.escape()
                output += (
                    escaped
                    if isinstance(escaped, str)
                    else "[" + _ranges(escaped) + "]"
                )
            elif char == "[":
                output += self.klass()
            elif char == "$":
                output += "\\Z"
            elif (
                char == "("
                and self.pattern.startswith("?<", self.pos)
                and self.peek(2) not in "=!"
            ):
                # a named group
                self.pos += 2
                output += "(?P<"
            else:
                output += char
        return output


@lru_cache(maxsize=1024)
def ecma_regex(pattern):
    """Compile an ECMA 262 pattern.

    :raises re.error: the pattern is not a valid regular expression
    """
    return re.compile(_Scanner(pattern).translate())
