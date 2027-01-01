"""
jsonspec.pointer.bases
~~~~~~~~~~~~~~~~~~~~~~

"""

__all__ = ["DocumentPointer", "Pointer", "PointerToken"]

import logging
import re
from abc import ABCMeta, abstractmethod
from collections.abc import Mapping, Sequence
from urllib.parse import quote, unquote

from .exceptions import (
    ExtractError,
    LastElement,
    OutOfBounds,  # noqa
    OutOfRange,
    ParseError,
    RefError,
    UnstagedError,
    WrongType,
)

logger = logging.getLogger(__name__)

#: RFC 3986 fragment characters kept as they are (besides ALPHA / DIGIT / "-._~")
FRAGMENT_SAFE = "/!$&'()*+,;=:@?"
#: RFC 6901, section 3: escaped = "~" ( "0" / "1" )
INVALID_ESCAPE = re.compile("~(?![01])")
#: RFC 6901, section 4: array-index = %x30 / ( %x31-39 *(%x30-39) )
ARRAY_INDEX = re.compile("0|[1-9][0-9]*")


class DocumentPointer:
    """Defines a document pointer: a URI whose fragment is a JSON pointer.

    The fragment is percent-encoded (RFC 6901, section 6): ``#/c%25d``
    points at member ``c%d``.

    :ivar document: document name
    :ivar pointer: pointer
    """

    def __init__(self, pointer):
        """
        :param pointer: a string or DocumentPointer instance
        """
        if isinstance(pointer, DocumentPointer):
            document, path = pointer
        elif "#" not in pointer:
            logger.debug("# is missing %r", pointer)
            document, path = pointer, ""
        else:
            document, path = pointer.split("#", 1)
            path = unquote(path)
        self.document = document
        self.pointer = Pointer(path)

    def extract(self, obj, bypass_ref=False):
        """
        Extract subelement from obj, according to pointer.
        It assums that document is the object.

        :param obj: the object source
        :param bypass_ref: disable JSON Reference errors
        """
        return self.pointer.extract(obj, bypass_ref)

    def is_inner(self):
        """Tells if pointer refers to an inner document"""
        return self.document == ""

    def endswith(self, txt):
        """used by os.path.join"""
        return str(self).endswith(txt)

    def __iadd__(self, txt):
        """append fragments"""
        data = str(self) + txt
        return DocumentPointer(data)

    def __iter__(self):
        """Return document and pointer."""
        return iter([self.document, self.pointer])

    def __eq__(self, other):
        if isinstance(other, (str, DocumentPointer)):
            return str(other) == self.__str__()
        return NotImplemented

    def __hash__(self):
        return hash(self.__str__())

    def __str__(self):
        return "{}#{}".format(
            self.document, quote(str(self.pointer), safe=FRAGMENT_SAFE)
        )

    def __repr__(self):
        return "<DocumentPointer({})".format(self)


class Pointer:
    """Defines a pointer

    :ivar tokens: list of PointerToken
    """

    def __init__(self, pointer):
        """
        :param pointer: a string or Pointer instance
        """
        self.tokens = self.parse(pointer)

        if self.tokens:
            self.tokens[-1].last = True

    def parse(self, pointer):
        """parse pointer into tokens"""
        if isinstance(pointer, Pointer):
            return pointer.tokens[:]
        elif pointer == "":
            return []

        tokens = []
        staged, _, children = pointer.partition("/")
        if staged:
            try:
                token = StagesToken(staged)
                token.last = False
                tokens.append(token)
            except ValueError:
                raise ParseError(pointer, "pointer must start with / or int")

        if _:
            for part in children.split("/"):
                if INVALID_ESCAPE.search(part):
                    raise ParseError(pointer, "~ escapes only 0 and 1")
                part = part.replace("~1", "/")
                part = part.replace("~0", "~")
                token = ChildToken(part)
                token.last = False
                tokens.append(token)

        return tokens

    def extract(self, obj, bypass_ref=False):
        """
        Extract subelement from obj, according to tokens.

        :param obj: the object source
        :param bypass_ref: disable JSON Reference errors
        """
        for token in self.tokens:
            obj = token.extract(obj, bypass_ref)
        return obj

    def __iter__(self):
        """Walk thru tokens."""
        return iter(self.tokens)

    def __eq__(self, other):
        if isinstance(other, (str, Pointer)):
            return str(other) == self.__str__()
        return NotImplemented

    def __hash__(self):
        return hash(self.__str__())

    def __str__(self):
        output = ""
        for part in self.tokens:
            if isinstance(part, StagesToken):
                output += part
                continue
            part = part.replace("~", "~0")
            part = part.replace("/", "~1")
            output += "/" + part
        return output

    def __repr__(self):
        return "<{}({!r})>".format(self.__class__.__name__, self.__str__())


class PointerToken(str, metaclass=ABCMeta):
    """
    A single token
    """

    @abstractmethod
    def extract(self, obj, bypass_ref=False):
        """
        Extract parents or subelement from obj, according to current token.

        :param obj: the object source
        :param bypass_ref: disable JSON Reference errors
        """
        pass


class StagesToken(PointerToken):
    """
    A parent token
    """

    def __init__(self, value, *args, **kwargs):
        value = str(value)
        member = False
        if value.endswith("#"):
            value = value[:-1]
            member = True
        self.stages = int(value)
        self.member = member

    def extract(self, obj, bypass_ref=False):
        """
        Extract parent of obj, according to current token.

        :param obj: the object source
        :param bypass_ref: not used
        """
        for i in range(0, self.stages):
            try:
                obj = obj.parent_obj
            except AttributeError:
                raise UnstagedError(
                    obj,
                    "{!r} must be staged before exploring its parents".format(obj),
                )
        if self.member:
            return obj.parent_member
        return obj


class ChildToken(PointerToken):
    """
    A child token
    """

    def extract(self, obj, bypass_ref=False):
        """
        Extract subelement from obj, according to current token.

        :param obj: the object source
        :param bypass_ref: disable JSON Reference errors
        """
        try:
            if isinstance(obj, Mapping):
                if not bypass_ref and isinstance(obj.get("$ref"), str):
                    raise RefError(obj, "presence of a $ref member")
                obj = self.extract_mapping(obj)
            elif isinstance(obj, Sequence) and not isinstance(obj, str):
                obj = self.extract_sequence(obj)
            else:
                raise WrongType(
                    obj, "{!r} does not apply for {!r}".format(str(self), obj)
                )

            if isinstance(obj, Mapping):
                if not bypass_ref and isinstance(obj.get("$ref"), str):
                    raise RefError(obj, "presence of a $ref member")
            return obj
        except ExtractError:
            raise
        except Exception as error:
            args = [arg for arg in error.args if arg not in (self, obj)]
            raise ExtractError(obj, *args)

    def extract_mapping(self, obj):
        if self in obj:
            return obj[self]

        if ARRAY_INDEX.fullmatch(self):
            key = int(self)
            if key in obj:
                return obj[key]

        raise OutOfBounds(obj, "member {!r} not found".format(str(self)))

    def extract_sequence(self, obj):
        if self == "-":
            raise LastElement(obj, "last element is needed")
        if not ARRAY_INDEX.fullmatch(self):
            raise WrongType(obj, "{!r} does not apply for sequence".format(str(self)))
        try:
            return obj[int(self)]
        except IndexError:
            raise OutOfRange(obj, "element {!r} not found".format(str(self)))

    def __repr__(self):
        return "<{}({!r})>".format(self.__class__.__name__, str(self))
