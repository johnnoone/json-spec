"""
tests.test_ecma_regex
~~~~~~~~~~~~~~~~~~~~~

Patterns are ECMA 262 regular expressions, not Python ones.
"""

import re

import pytest

from jsonspec.validators import CompilationError, ValidationError, load
from jsonspec.validators.ecma import ecma_regex
from jsonspec.validators.util import validate_regex


@pytest.mark.parametrize(
    "pattern, text, found",
    [
        (r"^\d$", "4", True),
        (r"^\d$", "\u07c0", False),  # NKO DIGIT ZERO
        (r"^\D$", "\u07c0", True),
        (r"^\w$", "\xe9", False),
        (r"^\W$", "\xe9", True),
        (r"^\s$", "\ufeff", True),
        (r"^\S$", "\ufeff", False),
        (r"^[\d]$", "\u07c0", False),
        (r"^[\w-]+$", "a-b_c", True),
        (r"^\cC$", "\x03", True),
        (r"^\cc$", "\x03", True),
        (r"^\cC$", r"\cC", False),
        (r"^abc$", "abc\n", False),
        (r"^abc$", "abc", True),
        (r"\p{Letter}cole", "l'\xe9cole", True),
        (r"\p{Letter}cole", "L'\xc9COLE", False),
        (r"^\p{digit}+$", "\u09ea\u09e8", True),
        (r"^\p{digit}+$", "-%#", False),
        ("[^]", "\n", True),
        (r"^\t$", "\t", True),
        (r"^[a-z]+\.json$", "foo.json", True),
        (r"\$", "$", True),
        (r"[$]", "$", True),
        (r"^\\d$", r"\d", True),
        (r"^\\d$", "4", False),
        (r"^[\D]$", "\u07c0", True),
        (r"^[\D]$", "4", False),
        (r"^[\W]$", "\xe9", True),
        (r"^[\S]$", " ", False),
        (r"^[^\d]$", "a", True),
        (r"[]", "a", False),
        (r"(?<=foo)bar", "foobar", True),
        (r"^(?<x>a)\k<x>$", "aa", True),
        (r"^\P{Letter}$", "4", True),
        (r"[a[b]", "[", True),
    ],
)
def test_ecma_semantics(pattern, text, found):
    assert bool(ecma_regex(pattern).search(text)) is found


@pytest.mark.parametrize("pattern", ["(unclosed", "[a", "\\", r"\p{Nope}", r"\p{L"])
def test_not_a_regex(pattern):
    with pytest.raises(re.error):
        ecma_regex(pattern)
    with pytest.raises(ValidationError):
        validate_regex(pattern)


@pytest.mark.parametrize("pattern", [r"(?<=foo)bar", r"(?<!foo)bar", r"(?<=a+)b"])
def test_lookbehind_is_ecma_262(pattern):
    # ES2018; the current JSON-Schema-Test-Suite takes it for every draft
    assert validate_regex(pattern) == pattern
    if "+" not in pattern:
        # Python's re runs fixed-width lookbehinds only
        assert ecma_regex(pattern)


@pytest.mark.parametrize(
    "spec",
    [
        "http://json-schema.org/draft-03/schema#",
        "http://json-schema.org/draft-04/schema#",
    ],
)
def test_a_bad_pattern_fails_to_compile(spec):
    with pytest.raises(CompilationError):
        load({"pattern": "(unclosed"}, spec=spec)
    with pytest.raises(CompilationError):
        load({"patternProperties": {"(unclosed": {}}}, spec=spec)


def test_validate_regex_takes_ecma_only_syntax():
    assert validate_regex("[^]") == "[^]"


@pytest.mark.parametrize(
    "spec",
    [
        "http://json-schema.org/draft-03/schema#",
        "http://json-schema.org/draft-04/schema#",
    ],
)
def test_pattern_and_pattern_properties_are_ecma(spec):
    assert load({"pattern": r"^\d+$"}, spec=spec).validate("42") == "42"
    with pytest.raises(ValidationError):
        load({"pattern": r"^\d+$"}, spec=spec).validate("\u09ea\u09e8")
    schema = {"patternProperties": {r"^\w+$": {"type": "integer"}}}
    with pytest.raises(ValidationError):
        load(schema, spec=spec).validate({"abc": "x"})
    assert load(schema, spec=spec).validate({"\xe9": "x"}) == {"\xe9": "x"}


@pytest.mark.parametrize(
    "pattern, text, found",
    [
        # ECMA 262 Annex B: a class escape at either end of "-" makes it literal
        (r"^[+-\d]$", "/", False),
        (r"^[+-\d]$", "-", True),
        (r"^[+-\d]$", "5", True),
        (r"^[.-\w]$", "/", False),
        (r"^[\s-z]$", "-", True),
        (r"^[\s-z]$", "y", False),
        (r"^[\d-z]$", "-", True),
        (r"^[\d-z]$", "5", True),
        (r"^[a-c-e]$", "-", True),
        (r"^[a-c-e]$", "d", False),
        (r"^[--z]$", "a", True),
        (r"^[a-]$", "-", True),
    ],
)
def test_ranges_next_to_class_escapes(pattern, text, found):
    assert bool(ecma_regex(pattern).search(text)) is found


@pytest.mark.parametrize(
    "name, inside",
    [
        ("Sc", "$"),
        ("Pd", "-"),
        ("Mn", "\u0301"),
        ("Cc", "\x07"),
        ("C", "\x07"),
        ("Other", "\x07"),
        ("Ps", "("),
        ("Pe", ")"),
        ("Sm", "+"),
        ("So", "\xa9"),
        ("Zl", "\u2028"),
        ("Zp", "\u2029"),
        ("LC", "a"),
        ("Cased_Letter", "A"),
        ("Control", "\x07"),
        ("Math_Symbol", "+"),
    ],
)
def test_every_general_category(name, inside):
    assert ecma_regex(r"^\p{" + name + "}$").search(inside)


def test_format_regex_accepts_lookbehind_syntax_inside_a_class():
    assert validate_regex("[(?<=]") == "[(?<=]"


def test_a_group_name_python_rejects():
    assert ecma_regex(r"^(?<$x>a)\k<$x>$").search("aa")


@pytest.mark.parametrize(
    "pattern, text, found",
    [
        (r"^.$", "a", True),
        (r"^.$", "\n", False),
        (r"^.$", "\r", False),
        (r"^.$", "\u2028", False),
        (r"^.$", "\u2029", False),
        (r"^[.]$", "\r", False),
        (r"^a{,2}$", "a{,2}", True),
        (r"^a{2}$", "aa", True),
        (r"^a{1,}$", "aaa", True),
        (r"^{$", "{", True),
        (r"^x{a}$", "x{a}", True),
        (r"^a+?$", "aa", True),
        (r"^a{1,2}?$", "a", True),
    ],
)
def test_dot_and_braces(pattern, text, found):
    assert bool(ecma_regex(pattern).search(text)) is found


@pytest.mark.parametrize(
    "pattern",
    [
        r"\a",
        r"\A",
        r"\Z",
        r"\z",
        r"\e",
        "(?P<n>a)",
        "(?P=n)",
        "(?#c)",
        "(?i)a",
        "(?ims)a",
        "(?>a)",
        "a++",
        "a*+",
        "a?+",
        "a{2}+",
        "a{1,2}*",
    ],
)
def test_python_only_syntax_is_not_ecma_262(pattern):
    with pytest.raises(re.error):
        ecma_regex(pattern)
    with pytest.raises(ValidationError):
        validate_regex(pattern)
