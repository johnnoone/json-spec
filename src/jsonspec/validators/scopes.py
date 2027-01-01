"""
jsonspec.validators.scopes
~~~~~~~~~~~~~~~~~~~~~~~~~~

Index the ids of the schemas a compilation reaches.

An ``id`` names the subschema it sits in, resolved against the id of the
nearest schema around it. A ``$ref`` is then resolved against those names
before the provider is asked.
"""

from collections.abc import Mapping, MutableMapping
from urllib.parse import urljoin

from jsonspec.reference.exceptions import NotFound

__all__ = ["SchemaIndex", "split_uri"]

# keywords whose value is a schema, or a list of schemas
_SCHEMAS = ("additionalItems", "additionalProperties", "items", "not", "extends")
_SCHEMA_LISTS = ("allOf", "anyOf", "oneOf", "items", "extends", "type", "disallow")
# keywords whose value maps names to schemas
_SCHEMA_MAPS = ("properties", "patternProperties", "definitions", "dependencies")


def join_uri(base, reference):
    """Resolve ``reference`` against ``base`` (RFC 3986, section 5.2).

    urljoin resolves nothing against a scheme it does not know as
    hierarchical, such as urn: a fragment still replaces the base's.
    """
    if not reference:
        return base
    if reference.startswith("#"):
        return (base or "").partition("#")[0] + reference
    return urljoin(base, reference)


def split_uri(uri):
    """Split ``uri`` into its document and its fragment."""
    document, _, fragment = str(uri).partition("#")
    return document, fragment


def is_plain_name(fragment):
    """Tells if a fragment is a name (``#foo``) rather than a JSON pointer."""
    return bool(fragment) and not fragment.startswith("/")


def _subschemas(schema):
    for keyword in _SCHEMAS:
        if isinstance(schema.get(keyword), Mapping):
            yield schema[keyword]
    for keyword in _SCHEMA_LISTS:
        if isinstance(schema.get(keyword), list):
            yield from (item for item in schema[keyword] if isinstance(item, Mapping))
    for keyword in _SCHEMA_MAPS:
        if isinstance(schema.get(keyword), Mapping):
            yield from (
                value
                for value in schema[keyword].values()
                if isinstance(value, Mapping)
            )


class SchemaIndex(MutableMapping):
    """The documents and ids of one compilation, over a provider.

    Documents are indexed the first time they are read. What is indexed or
    set stays here: the provider is never written.

    :ivar provider: the documents to fall back on
    """

    def __init__(self, provider=None):
        self.provider = {} if provider is None else provider
        self.names = {}
        self.indexed = set()

    def index(self, schema, uri):
        """Name ``schema``, found at ``uri``, and the subschemas in it."""
        document, fragment = split_uri(uri)
        if not fragment:
            self.indexed.add(document)
            if document:
                self.names.setdefault(document, schema)
        self._walk(schema, uri)

    def _walk(self, schema, base):
        if not isinstance(schema, Mapping):
            return
        # a $ref stands for its target: an id beside it names nothing
        if not isinstance(schema.get("$ref"), str) and isinstance(
            schema.get("id"), str
        ):
            base = join_uri(base, schema["id"])
            document, fragment = split_uri(base)
            if not fragment:
                self.names.setdefault(document, schema)
            elif is_plain_name(fragment):
                self.names.setdefault(base, schema)
        for subschema in _subschemas(schema):
            self._walk(subschema, base)

    def __getitem__(self, uri):
        uri = str(uri)
        if uri in self.names:
            # an id may name a subschema after a document that does not exist
            return self.names[uri]
        document, fragment = split_uri(uri)
        if document not in self.indexed:
            # read the document once, so that its ids are known
            try:
                obj = (
                    self.names[document]
                    if document in self.names
                    else self.provider[document]
                )
            except (KeyError, NotFound):
                if fragment:
                    raise KeyError(uri) from None
            else:
                self.index(obj, document)
        if uri in self.names:
            return self.names[uri]
        if fragment:
            raise KeyError(uri)
        return self.provider[uri]

    def __setitem__(self, uri, obj):
        self.names.setdefault(str(uri), obj)

    def __delitem__(self, uri):
        del self.names[str(uri)]

    def __iter__(self):
        yield from self.names
        yield from (key for key in self.provider if key not in self.names)

    def __len__(self):
        return len(set(self.names) | set(self.provider))
