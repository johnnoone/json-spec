"""
jsonspec.validators
~~~~~~~~~~~~~~~~~~~

"""

# imported to register their compilers
from . import draft03, draft04  # noqa: F401
from .bases import ReferenceValidator, Validator
from .draft03 import Draft03Validator
from .draft04 import Draft04Validator
from .exceptions import CompilationError, ReferenceError, ValidationError
from .factorize import Context, Factory, register

__all__ = [
    "load",
    "register",
    "Factory",
    "Context",
    "Validator",
    "ReferenceValidator",
    "Draft03Validator",
    "Draft04Validator",
    "CompilationError",
    "ReferenceError",
    "ValidationError",
]


def load(schema, uri=None, spec=None, provider=None):
    """Scaffold a validator against a schema.

    :param schema: the schema to compile into a Validator
    :type schema: Mapping
    :param uri: the uri of the schema.
                it may be ignored in case of not cross
                referencing.
    :type uri: Pointer, str
    :param spec: fallback to this spec if the schema does not provides ts own
    :type spec: str
    :param provider: the other schemas, in case of cross
                     referencing
    :type provider: Mapping, Provider...
    """
    factory = Factory(provider, spec)
    return factory(schema, uri or "#")
