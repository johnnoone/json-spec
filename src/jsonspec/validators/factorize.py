"""
jsonspec.validators.factorize
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

"""

import logging
from collections.abc import Mapping
from functools import partial

from jsonspec.pointer import DocumentPointer
from jsonspec.pointer.exceptions import ExtractError
from jsonspec.reference import LocalRegistry
from jsonspec.reference.exceptions import NotFound
from jsonspec.reference.util import ref

from .exceptions import CompilationError
from .formats import FormatRegistry
from .scopes import SchemaIndex, is_plain_name, join_uri, split_uri

__all__ = ["Context", "Factory", "register"]

logger = logging.getLogger(__name__)


class Context:
    """

    :ivar factory: global factory
    :ivar registry: the current registry
    :ivar spec: the current spec
    :ivar formats: the current formats exposed
    """

    def __init__(self, factory, registry, spec=None, formats=None):
        self.factory = factory
        self.registry = registry
        self.spec = spec
        self.formats = formats

    def __call__(self, schema, pointer):
        return self.factory(schema, pointer, self.spec)

    def resolve(self, pointer):
        index = self.registry.provider
        document, fragment = split_uri(pointer)
        if is_plain_name(fragment):
            # a name that an id gave to a subschema
            try:
                schema = index[str(pointer)]
            except KeyError as error:
                raise CompilationError(f"{str(pointer)!r} not registered") from error
            if not document:
                # a subschema of this document: "#" inside it is still its root
                return self.factory.local(
                    schema, str(pointer), self.registry, self.spec
                )
            return self.factory(schema, str(pointer), self.spec, index=index)
        try:
            dp = DocumentPointer(pointer)
            schema, scope = self.extract(dp)
            if dp.is_inner():
                logger.debug("resolve inner %s", pointer)
                return self.factory.local(
                    schema, pointer, self.registry, self.spec, scope=scope
                )

            logger.debug("resolve outside %s", pointer)
            return self.factory(schema, pointer, self.spec, index=index, scope=scope)
        except (ExtractError, NotFound) as error:
            raise CompilationError(
                f"cannot resolve {str(pointer)!r}: {error}"
            ) from error

    def extract(self, dp):
        """The schema ``dp`` points to, and its scope if an id changed it.

        A $ref on the way is followed; a $ref at the end is left to the
        compiler, which resolves it against the right base. The ids of the
        schemas on the way set that base.
        """
        obj, fetcher = self.registry.prototype(dp)
        base = scope = dp.document
        for token in dp.pointer:
            if isinstance(obj, Mapping) and isinstance(obj.get("id"), str):
                base = join_uri(base, obj["id"])
            obj = token.extract(obj, bypass_ref=True)
            reference = ref(obj)
            if reference and not token.last:
                # relative to the ids around it; its target is the new base
                target = join_uri(base, reference)
                obj = fetcher.resolve(target)
                base = target.partition("#")[0] or base
        return obj, (None if base == scope else base)


class Factory:
    """

    :ivar provider: global registry
    :ivar spec: default spec
    """

    spec = "http://json-schema.org/draft-04/schema#"
    compilers = {}

    def __init__(self, provider=None, spec=None, formats=None):
        self.provider = provider or {}
        self.spec = spec or self.spec
        if not isinstance(formats, FormatRegistry):
            formats = FormatRegistry(formats)
        self.formats = formats

    def __call__(self, schema, pointer, spec=None, index=None, scope=None):
        if not isinstance(schema, Mapping):
            raise CompilationError("a schema is an object", schema)
        try:
            spec = schema.get("$schema", spec or self.spec)
            compiler = self.compilers[spec]
        except KeyError as error:
            raise CompilationError(f"{spec!r} not registered", schema) from error

        if index is None:
            # a new compilation: its ids stay out of the provider
            index = SchemaIndex(self.provider)
            index.index(schema, str(pointer))
        registry = LocalRegistry(schema, index)
        context = Context(self, registry, spec, self.formats)
        return self.compile(compiler, schema, pointer, context, scope)

    def local(self, schema, pointer, registry, spec=None, scope=None):
        if not isinstance(schema, Mapping):
            raise CompilationError("a schema is an object", schema)
        try:
            spec = schema.get("$schema", spec or self.spec)
            compiler = self.compilers[spec]
        except KeyError as error:
            raise CompilationError(f"{spec!r} not registered") from error

        context = Context(self, registry, spec, self.formats)
        return self.compile(compiler, schema, pointer, context, scope)

    @staticmethod
    def compile(compiler, schema, pointer, context, scope=None):
        if scope is None:
            return compiler(schema, pointer, context)
        # the ids around the schema moved its base away from its pointer
        return compiler(schema, pointer, context, scope=scope)

    @classmethod
    def register(cls, spec, compiler):
        cls.compilers[spec] = compiler
        return compiler


def register(compiler=None, spec=None):
    """
    Expose compiler to factory.

    :param compiler: the callable to expose
    :type compiler: callable
    :param spec: name of the spec
    :type spec: str

    It can be used as a decorator::

        @register(spec='my:first:spec')
        def my_compiler(schema, pointer, context):
            return Validator(schema)

    or as a function::

        def my_compiler(schema, pointer, context):
            return Validator(schema)

        register(my_compiler, 'my:second:spec')

    """
    if not spec:
        raise CompilationError("Spec is required")
    if not compiler:
        return partial(register, spec=spec)
    return Factory.register(spec, compiler)
