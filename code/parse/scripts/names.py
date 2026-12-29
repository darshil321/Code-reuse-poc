"""The names that code goes by when it does not say one itself."""

import os
import re

from parse.nodes import text_of

WRAPPERS = re.compile(r"^(memo|forwardRef|observer|with[A-Z]\w*)$")
FUNCTIONS = ("arrow_function", "function_expression", "function")


def file_name(path):
    """What people call the one thing a file is about: its own name, or its folder's for an index file."""
    stem, folder = os.path.splitext(os.path.basename(path))[0], os.path.basename(os.path.dirname(path))
    return folder if stem in ("index", "+page", "+layout") and folder else stem


def wrapped_name(node, source):
    """`Card` in `Card`, `memo(withTheme(Card))` and `connect(state)(Card)`; None when there is no such name.

    What other calls return is something else than what they are given: `createStore(reducer)` is not `reducer`.
    """
    if node is not None and node.type == "identifier":
        return text_of(node, source)
    called, inside = (node and node.child_by_field_name(field) for field in ("function", "arguments"))
    if node is None or node.type != "call_expression" or called is None or inside is None:
        return None
    wraps, in_two_steps = WRAPPERS.match(text_of(called, source).split(".")[-1]), called.type == "call_expression"
    first = next((argument for argument in inside.named_children if argument.type != "comment"), None)
    name = wrapped_name(first, source) if wraps or in_two_steps else None
    return name if wraps or name and name[0].isupper() else None


def declared_name(node, found):
    """Of a function or class; one without a name is called like its file."""
    name = node.child_by_field_name("name")
    return found.text(name) if name else file_name(found.path)
