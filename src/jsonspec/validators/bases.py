"""
jsonspec.validators.bases
~~~~~~~~~~~~~~~~~~~~~~~~~

"""

import logging
from abc import ABCMeta, abstractmethod

from jsonspec.pointer import DocumentPointer

from .exceptions import CompilationError, ValidationError
from .scopes import is_plain_name, split_uri

__all__ = ["ValidationError", "Validator", "ReferenceValidator"]

logger = logging.getLogger(__name__)


class Validator(metaclass=ABCMeta):
    """
    The mother of Validators.
    """

    #: indicates current uri
    uri = None

    default = None

    def __init__(self, **attrs):
        self.uri = attrs.pop("uri", None)

    @abstractmethod
    def has_default(self):
        pass

    @abstractmethod
    def is_optional(self):
        """
        Indicates if the instance must be defined.
        """
        pass

    @abstractmethod
    def validate(self, obj, pointer=None):
        """
        Validate object.

        :param obj: the object to validate
        :param pointer: the object pointer
        """
        pass

    def __call__(self, obj, pointer=None):
        """shortcut for validate()"""
        return self.validate(obj, pointer)


class ReferenceValidator(Validator):
    """
    Reference a validator to his pointer.

    :ivar pointer: the pointer to the validator
    :ivar context: the context object
    :ivar default: return the default validator
    :ivar validator: return the lazy loaded validator

    >>> validator = ReferenceValidator('http://json-schema.org/geo#', context)
    >>> assert validator({
    >>>     'latitude': 0.0124,
    >>>     'longitude': 1.2345
    >>> })
    """

    def __init__(self, pointer, context):
        super(ReferenceValidator, self).__init__()
        _, fragment = split_uri(pointer)
        # a plain name (#foo) is no JSON pointer
        self.pointer = pointer if is_plain_name(fragment) else DocumentPointer(pointer)
        self.context = context
        self.uri = str(self.pointer)

    @property
    def validator(self):
        if not hasattr(self, "_validator"):
            validator, seen = self, set()
            while isinstance(validator, ReferenceValidator):
                # a $ref to a $ref...: it must end on a schema
                registry = validator.context.registry
                key = (id(getattr(registry, "doc", registry)), validator.uri)
                if key in seen:
                    raise CompilationError("$ref cycle through {!r}".format(self.uri))
                seen.add(key)
                validator = validator.context.resolve(validator.pointer)
            self._validator = validator
        return self._validator

    def has_default(self):
        return self.validator.has_default()

    @property
    def default(self):
        return self.validator.default

    def is_optional(self):
        return self.validator.is_optional()

    def validate(self, obj, pointer=None):
        """
        Validate object against validator.

        :param obj: the object to validate
        :param pointer: the object pointer
        """
        return self.validator.validate(obj, pointer)
