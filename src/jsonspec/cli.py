"""
jsonspec.cli
~~~~~~~~~~~~

"""

import argparse
import logging
import os
import stat
import sys
from functools import wraps
from importlib.metadata import entry_points as load_entry_points
from pathlib import Path
from textwrap import dedent
from urllib.parse import quote, unquote, urlsplit
from urllib.request import url2pathname

from jsonspec import driver
from jsonspec.reference.bases import Provider
from jsonspec.reference.exceptions import NotFound
from jsonspec.reference.providers import SpecProvider

try:
    from termcolor import colored
except ImportError:

    def colored(string, *args, **kwargs):
        return string


#: an option left out, where None is the JSON value null
ABSENT = object()


def disable_logging(func):
    """
    Temporary disable logging.
    """
    handler = logging.NullHandler()

    @wraps(func)
    def wrapper(*args, **kwargs):
        logger = logging.getLogger()
        logger.addHandler(handler)
        resp = func(*args, **kwargs)
        logger.removeHandler(handler)
        return resp

    return wrapper


def format_output(func):
    """
    Format output.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            response = func(*args, **kwargs)
        except Exception as error:
            print(colored(error, "red"), file=sys.stderr)
            sys.exit(1)
        else:
            print(response)
            sys.exit(0)

    return wrapper


def JSONStruct(string):
    return driver.loads(string)


def JSONFile(string):
    """Load the json document at path ``string`` (``-`` reads stdin)."""
    if string == "-":
        return driver.load(sys.stdin)
    try:
        with open(string, encoding="utf-8") as file:
            return driver.load(file)
    except OSError as error:
        raise argparse.ArgumentTypeError(f"can't open '{string}': {error}") from error


def document_arguments(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--document-json",
        type=JSONStruct,
        help="json structure",
        dest="document_json",
        default=ABSENT,
        metavar="<doc>",
    )
    group.add_argument(
        "--document-file",
        type=JSONFile,
        help="json filename",
        dest="document_file",
        default=ABSENT,
        metavar="<doc>",
    )


def schema_arguments(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--schema-json",
        type=JSONStruct,
        help="json structure",
        dest="schema_json",
        default=ABSENT,
        metavar="<schema>",
    )
    group.add_argument(
        "--schema-file",
        help="json filename",
        dest="schema_file",
        default=ABSENT,
        metavar="<schema>",
    )


def fragment_arguments(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--fragment-json",
        type=JSONStruct,
        help="json structure",
        dest="fragment_json",
        default=ABSENT,
        metavar="<fragment>",
    )
    group.add_argument(
        "--fragment-file",
        type=JSONFile,
        help="json filename",
        dest="fragment_file",
        default=ABSENT,
        metavar="<fragment>",
    )


def indentation_arguments(parser):
    parser.add_argument(
        "--indent", type=int, help="return an indented json", metavar="<indentation>"
    )


def pointer_arguments(parser):
    parser.add_argument("pointer", type=str, help="json pointer", metavar="<pointer>")


def target_arguments(parser):
    parser.add_argument(
        "-t",
        "--target-pointer",
        help="target pointer",
        dest="target",
        metavar="<target>",
    )


def parse_document(args):
    document = None
    if args.document_json is not ABSENT:
        document = args.document_json
    elif args.document_file is not ABSENT:
        document = args.document_file
    else:
        mode = os.fstat(0).st_mode
        if stat.S_ISFIFO(mode):
            # cat doc.json | cmd
            document = driver.load(sys.stdin)
        elif stat.S_ISREG(mode):
            # cmd < doc.json
            document = driver.load(sys.stdin)

    setattr(args, "document", document)
    return args


def either(first, second, default=None):
    """The value given: JSON values such as 0, {} or null are falsy."""
    if first is not ABSENT:
        return first
    return default if second is ABSENT else second


def json_pointer(pointer):
    """A pointer in its URI fragment form ("#/a%25b") or as is ("/a%b")."""
    if pointer.startswith("#"):
        return unquote(pointer[1:])
    return pointer


def parse_fragment(args):
    setattr(args, "fragment", either(args.fragment_json, args.fragment_file))
    return args


def parse_pointer(args):
    setattr(args, "pointer", json_pointer(args.pointer))


def parse_schema(args):
    schema, uri = either(args.schema_json, ABSENT), None
    if args.schema_file is not ABSENT:
        schema = JSONFile(args.schema_file)
        if args.schema_file != "-":
            # its relative $ref are relative to the file
            uri = Path(args.schema_file).resolve().as_uri()
    setattr(args, "schema", schema)
    setattr(args, "schema_uri", uri)
    return args


class FileProvider(Provider):
    """Reads the documents of file: URIs when asked, the specs otherwise."""

    def __init__(self):
        self.specs = SpecProvider()
        self.files = {}

    def __getitem__(self, uri):
        uri = uri.partition("#")[0]
        if not uri.startswith("file:"):
            return self.specs[uri]
        if uri not in self.files:
            path = url2pathname(urlsplit(uri).path)
            try:
                with open(path, encoding="utf-8") as file:
                    self.files[uri] = driver.load(file)
            except OSError as error:
                raise NotFound(uri) from error
        return self.files[uri]

    def __iter__(self):
        yield from self.files
        yield from self.specs

    def __len__(self):
        return len(self.files) + len(self.specs)


def parse_target(args):
    if args.target is None:
        raise ValueError("target is required")
    setattr(args, "target", json_pointer(args.target))


class Command:
    help = None
    description = None
    epilog = None

    def __init__(self, parser=None):
        self.parser = parser or argparse.ArgumentParser(
            description=self.description, epilog=self.epilog
        )
        self.parser.set_defaults(func=self)
        self.arguments(self.parser)

    def arguments(self, parser):
        return

    def run(self, args=None):
        raise NotImplementedError

    def parse_args(self, args):
        return self.parser.parse_args(args)

    @disable_logging
    @format_output
    def __call__(self, args=None):
        return self.run(args)


class AddCommand(Command):
    """Add a fragment to a json document.

    examples::

        %(prog)s '#/foo/1' --fragment-file=fragment.json --document-json='{"foo": ["bar", "baz"]}'
        echo '{"foo": ["bar", "baz"]}' | %(prog)s '#/foo/1' --fragment-file=fragment.json
        %(prog)s '#/foo/1' --fragment-file=fragment.json --document-file=doc.json
        %(prog)s '#/foo/1' --fragment-file=fragment.json < doc.json
    """

    help = "add fragment to a document"

    def arguments(self, parser):
        pointer_arguments(parser)
        document_arguments(parser)
        fragment_arguments(parser)
        indentation_arguments(parser)

    def run(self, args):
        parse_pointer(args)
        parse_document(args)
        parse_fragment(args)

        from jsonspec.operations import Error, add
        from jsonspec.pointer import ParseError

        try:
            response = add(args.document, args.pointer, args.fragment)
            return driver.dumps(response, indent=args.indent)
        except Error as error:
            raise Exception(error) from error
        except ParseError as error:
            raise Exception(f"{args.pointer} is not a valid pointer") from error


class CheckCommand(Command):
    """Tests that a value at the target location is equal to a specified value.

    examples::

        %(prog)s '#/foo/1' --fragment-file=fragment.json --document-json='{"foo": ["bar", "baz"]}'
        echo '{"foo": ["bar", "baz"]}' | %(prog)s '#/foo/1' --fragment-file=fragment.json
        %(prog)s '#/foo/1' --fragment-file=fragment.json --document-file=doc.json
        %(prog)s '#/foo/1' --fragment-file=fragment.json < doc.json
    """

    help = "check member of a document"

    def arguments(self, parser):
        pointer_arguments(parser)
        document_arguments(parser)
        fragment_arguments(parser)

    def run(self, args):
        parse_pointer(args)
        parse_document(args)
        parse_fragment(args)

        from jsonspec.operations import Error, check
        from jsonspec.pointer import ParseError

        try:
            if check(args.document, args.pointer, args.fragment):
                return "It validates"
            else:
                raise Exception("It does not validate")
        except Error as error:
            raise Exception("It does not validate") from error
        except ParseError as error:
            raise Exception(f"{args.pointer} is not a valid pointer") from error


class CopyCommand(Command):
    """Copies the value at a specified location to the target location.

    examples::

        %(prog)s '#/foo/1' --target='#/foo/2' --document-json='{"foo": ["bar", "baz"]}'
        echo '{"foo": ["bar", "baz"]}' | %(prog)s '#/foo/1' --target='#/foo/2'
        %(prog)s '#/foo/1' --target='#/foo/2' --document-file=doc.json
        %(prog)s '#/foo/1' --target='#/foo/2' < doc.json
    """

    help = "copy a member of a document"

    def arguments(self, parser):
        pointer_arguments(parser)
        document_arguments(parser)
        target_arguments(parser)
        indentation_arguments(parser)

    def run(self, args):
        parse_pointer(args)
        parse_document(args)
        parse_target(args)

        from jsonspec.operations import Error, copy
        from jsonspec.pointer import ParseError

        try:
            response = copy(args.document, args.target, args.pointer)
            return driver.dumps(response, indent=args.indent)
        except Error as error:
            raise Exception(error) from error
        except ParseError as error:
            raise Exception(f"{args.pointer} is not a valid pointer") from error


class ExtractCommand(Command):
    """Extract a fragment from a json document.

    examples::

        %(prog)s '#/foo/1' --document-json='{"foo": ["bar", "baz"]}'
        echo '{"foo": ["bar", "baz"]}' | %(prog)s '#/foo/1'
        %(prog)s '#/foo/1' --document-file=doc.json
        %(prog)s '#/foo/1' < doc.json
    """

    help = "extract a member of a document"

    def arguments(self, parser):
        pointer_arguments(parser)
        document_arguments(parser)
        indentation_arguments(parser)

    def run(self, args):
        parse_pointer(args)
        parse_document(args)

        from jsonspec.pointer import ExtractError, ParseError, extract

        try:
            response = extract(args.document, args.pointer)
            return driver.dumps(response, indent=args.indent)
        except ExtractError as error:
            raise Exception(
                f"#{quote(args.pointer, safe='/')} does not match"
            ) from error
        except ParseError as error:
            raise Exception(f"{args.pointer} is not a valid pointer") from error


class MoveCommand(Command):
    """Removes the value at a specified location and adds it to the target location.

    examples::

        %(prog)s '#/foo/1' --target='#/foo/0' --document-json='{"foo": ["bar", "baz"]}'
        echo '{"foo": ["bar", "baz"]}' | %(prog)s '#/foo/1' --target='#/foo/0'
        %(prog)s '#/foo/1' --target='#/foo/0' --document-file=doc.json
        %(prog)s '#/foo/1' --target='#/foo/0' < doc.json
    """

    help = "move a member of a document"

    def arguments(self, parser):
        pointer_arguments(parser)
        document_arguments(parser)
        target_arguments(parser)
        indentation_arguments(parser)

    def run(self, args):
        parse_pointer(args)
        parse_target(args)
        parse_document(args)

        from jsonspec.operations import Error, move
        from jsonspec.pointer import ParseError

        try:
            response = move(args.document, args.target, args.pointer)
            return driver.dumps(response, indent=args.indent)
        except Error as error:
            raise Exception(error) from error
        except ParseError as error:
            raise Exception(f"{args.pointer} is not a valid pointer") from error


class RemoveCommand(Command):
    """Remove the value of pointer.

    examples:
      %(prog)s '#/foo/1' --document-json='{"foo": ["bar", "baz"]}'
      echo '{"foo": ["bar", "baz"]}' | %(prog)s '#/foo/1'
      %(prog)s '#/foo/1' --document-file=doc.json
      %(prog)s '#/foo/1' < doc.json

    """

    help = "remove a member of a document"

    def arguments(self, parser):
        pointer_arguments(parser)
        document_arguments(parser)
        indentation_arguments(parser)

    def run(self, args):
        parse_pointer(args)
        parse_document(args)

        from jsonspec.operations import Error, remove
        from jsonspec.pointer import ParseError

        try:
            response = remove(args.document, args.pointer)
            return driver.dumps(response, indent=args.indent)
        except Error as error:
            raise Exception(f"{args.pointer} does not match") from error
        except ParseError as error:
            raise Exception(f"{args.pointer} is not a valid pointer") from error


class ReplaceCommand(Command):
    """Replace a fragment to a json document.

    examples::

        %(prog)s '#/foo/1' --fragment-file=fragment.json --document-json='{"foo": ["bar", "baz"]}'
        echo '{"foo": ["bar", "baz"]}' | %(prog)s '#/foo/1' --fragment-file=fragment.json
        %(prog)s '#/foo/1' --fragment-file=fragment.json --document-file=doc.json
        %(prog)s '#/foo/1' --fragment-file=fragment.json < doc.json
    """

    help = "replace a member of a document"

    def arguments(self, parser):
        pointer_arguments(parser)
        document_arguments(parser)
        fragment_arguments(parser)
        indentation_arguments(parser)

    def run(self, args):
        parse_pointer(args)
        parse_document(args)
        parse_fragment(args)

        from jsonspec.operations import Error, replace
        from jsonspec.pointer import ParseError

        try:
            response = replace(args.document, args.pointer, args.fragment)
            return driver.dumps(response, indent=args.indent)
        except Error as error:
            raise Exception(error) from error
        except ParseError as error:
            raise Exception(f"{args.pointer} is not a valid pointer") from error


class ValidateCommand(Command):
    """Validate document against a schema.

    examples::

        %(prog)s --schema-file=schema.json --document-json='{"foo": ["bar", "baz"]}'
        echo '{"foo": ["bar", "baz"]}' | %(prog)s --schema-file=schema.json
        %(prog)s --schema-file=schema.json --document-file=doc.json
        %(prog)s --schema-file=schema.json < doc.json
    """

    help = "validate a document against a schema"

    def arguments(self, parser):
        document_arguments(parser)
        schema_arguments(parser)
        indentation_arguments(parser)

    def run(self, args):
        parse_document(args)
        parse_schema(args)

        from jsonspec.validators import ValidationError, load

        try:
            validator = load(args.schema, uri=args.schema_uri, provider=FileProvider())
            validated = validator.validate(args.document)
            return driver.dumps(validated, indent=args.indent)
        except ValidationError as error:
            msg = "document does not validate with schema.\n\n"
            for pointer, reasons in error.flatten().items():
                msg += f"  {pointer}\n"
                for reason in reasons:
                    msg += f"    - reason {reason}\n"
                msg += "\n"
            raise Exception(msg) from error


def get_parser():
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--version", action="version", version="%(prog)s 0.12.0")

    subparsers = parser.add_subparsers(
        help="choose one of these actions", dest="action", metavar="<action>"
    )
    subparsers.required = True
    cmds = []
    for entrypoint in load_entry_points(group="jsonspec.cli.commands"):
        logging.debug("loaded %s from %s", entrypoint, entrypoint.dist)
        cmds.append((entrypoint.name, entrypoint.load()))

    for name, command_class in sorted(cmds):
        description, help, epilog = None, None, None
        if command_class.__doc__:
            description, _, epilog = command_class.__doc__.lstrip().partition("\n\n")

            if description:
                description = description.replace("\n", " ")

            if epilog:
                epilog = dedent(epilog).replace("    ", "  ").replace("::\n\n", ":\n")
        description = command_class.description or description
        epilog = command_class.epilog or epilog
        help = command_class.help or description
        subparser = subparsers.add_parser(
            name,
            help=help,
            description=description,
            epilog=epilog,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )

        command_class(subparser)
    return parser


def main():
    logging.basicConfig()

    parser = get_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
