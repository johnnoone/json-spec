"""
jsonspec.reference.util
~~~~~~~~~~~~~~~~~~~~~~~

"""

__all__ = ["ref", "Mapping", "MutableMapping"]

from collections.abc import Mapping, MutableMapping


def ref(obj):
    """Extracts $ref of object: a reference is a string."""
    try:
        reference = obj["$ref"]
    except (KeyError, TypeError):
        return None
    return reference if isinstance(reference, str) else None
