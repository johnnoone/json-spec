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
- groups are named ``(?<name>...)`` and referred to as ``\\k<name>``;
- ``.`` matches no line terminator (``\\r``, U+2028, U+2029 either);
- a brace that starts no quantifier is a literal;
- Python-only syntax (``\\A``, ``(?P<n>...)``, ``(?i)``, ``a++``...) is an
  error, as ECMA 262 has none of it.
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

#: Unicode General_Category values, short and long (UCD PropertyValueAliases)
GENERAL_CATEGORIES = {
    "C": "Other", "Cc": "Control", "Cf": "Format", "Cn": "Unassigned",
    "Co": "Private_Use", "Cs": "Surrogate",
    "L": "Letter", "LC": "Cased_Letter", "Ll": "Lowercase_Letter",
    "Lm": "Modifier_Letter", "Lo": "Other_Letter", "Lt": "Titlecase_Letter",
    "Lu": "Uppercase_Letter",
    "M": "Mark", "Mc": "Spacing_Mark", "Me": "Enclosing_Mark", "Mn": "Nonspacing_Mark",
    "N": "Number", "Nd": "Decimal_Number", "Nl": "Letter_Number", "No": "Other_Number",
    "P": "Punctuation", "Pc": "Connector_Punctuation", "Pd": "Dash_Punctuation",
    "Pe": "Close_Punctuation", "Pf": "Final_Punctuation", "Pi": "Initial_Punctuation",
    "Po": "Other_Punctuation", "Ps": "Open_Punctuation",
    "S": "Symbol", "Sc": "Currency_Symbol", "Sk": "Modifier_Symbol",
    "Sm": "Math_Symbol", "So": "Other_Symbol",
    "Z": "Separator", "Zl": "Line_Separator", "Zp": "Paragraph_Separator",
    "Zs": "Space_Separator",
}  # fmt: skip

#: every name \\p{...} takes, to the categories it stands for
CATEGORIES = {}
for _code, _name in GENERAL_CATEGORIES.items():
    _codes = ("Lu", "Ll", "Lt") if _code == "LC" else (_code,)
    CATEGORIES[_code] = CATEGORIES[_name] = _codes
CATEGORIES.update(Combining_Mark=("M",), cntrl=("Cc",), punct=("P",), digit=("Nd",))


@lru_cache(maxsize=None)
def _category(codes):
    """The code point ranges of these general categories or major classes."""
    ranges, start = [], None
    for cp in range(MAX + 1):
        category = unicodedata.category(chr(cp))
        inside = category in codes or category[0] in codes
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


DASH = object()

#: the letters ECMA 262 escapes: \\d, \\n, \\cX, \\xHH, \\uHHHH, \\k<n>, \\p{..}...
ECMA_LETTER_ESCAPES = set("bBdDsSwWfnrtvcxukpP")
#: *, + and ? , or {n}, {n,} and {n,m}: any other brace is a literal
QUANTIFIER = re.compile(r"[*+?]|\{[0-9]+(?:,[0-9]*)?\}")


def _class_body(atoms):
    """Join the atoms of a class: "-" is a range only between two characters
    (ECMA 262 Annex B); beside a class escape such as \\d it is itself."""
    body, i = "", 0
    while i < len(atoms):
        atom = atoms[i]
        if isinstance(atom, list):
            body += _ranges(atom)
            i += 1
            continue
        left = "\\-" if atom is DASH else atom
        if (
            i + 2 < len(atoms)
            and atoms[i + 1] is DASH
            and not isinstance(atoms[i + 2], list)
        ):
            right = "\\-" if atoms[i + 2] is DASH else atoms[i + 2]
            body += left + "-" + right
            i += 3
            continue
        body += left
        i += 1
    return body


def _group_name(name):
    """A Python group name for an ECMA one, which may hold "$"."""
    return re.sub(r"[^\w]", lambda match: "_{:x}_".format(ord(match[0])), name)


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
            return "(?P={})".format(_group_name(name))
        if char.isascii() and char.isalpha() and char not in ECMA_LETTER_ESCAPES:
            # \a, \A, \Z, \z... are Python's, not ECMA 262's
            raise self.error("bad escape \\" + char)
        return "\\" + char

    def klass(self):
        """Read a character class, its opening bracket already read."""
        negated = self.peek() == "^"
        if negated:
            self.take()
        if self.peek() == "]":
            self.take()
            return "[\\s\\S]" if negated else "(?!)"
        atoms = []  # a character, DASH, or the ranges of a class escape
        while True:
            if self.pos >= len(self.pattern):
                raise self.error("unterminated character set")
            char = self.take()
            if char == "]":
                body = _class_body(atoms)
                return "[{}{}]".format("^" if negated else "", body)
            if char == "\\":
                atoms.append(self.escape())
            elif char == "-":
                atoms.append(DASH)
            elif char in "[&~|^":
                # not special in ECMA; Python reads some pairs as set operators
                atoms.append("\\" + char)
            else:
                atoms.append(char)

    def translate(self):
        output = ""
        quantified = False  # the last token was a quantifier
        while self.pos < len(self.pattern):
            char = self.take()
            quantifier = QUANTIFIER.match(self.pattern, self.pos - 1)
            if quantifier:
                if quantified:
                    # a++ is Python's possessive form: nothing to repeat in ECMA
                    raise self.error("nothing to repeat")
                self.pos = quantifier.end()
                output += quantifier[0]
                if self.peek() == "?":
                    # lazy
                    output += self.take()
                quantified = True
                continue
            quantified = False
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
            elif char == ".":
                # any character but ECMA's line terminators
                output += "[^\\n\\r\\u2028\\u2029]"
            elif char in "{}":
                # not a quantifier: a literal brace (ECMA 262 Annex B)
                output += "\\" + char
            elif char == "(" and self.peek() == "?":
                output += self.group()
            else:
                output += char
        return output

    def group(self):
        """Read the start of a (?...) group, its "(" already read."""
        if self.pattern.startswith(("?:", "?=", "?!", "?<=", "?<!"), self.pos):
            end = self.pos + (3 if self.pattern[self.pos + 1] == "<" else 2)
            text = "(" + self.pattern[self.pos : end]
            self.pos = end
            return text
        if self.pattern.startswith("?<", self.pos):
            # a named group
            end = self.pattern.find(">", self.pos)
            if end < 0:
                raise self.error("missing >")
            name = self.pattern[self.pos + 2 : end]
            self.pos = end + 1
            return "(?P<{}>".format(_group_name(name))
        # (?P<n>, (?#, (?i), (?>... are Python's
        raise self.error("unknown extension (" + self.pattern[self.pos : self.pos + 2])


@lru_cache(maxsize=1024)
def ecma_regex(pattern):
    """Compile an ECMA 262 pattern.

    :raises re.error: the pattern is not a valid regular expression
    """
    return re.compile(_Scanner(pattern).translate())
