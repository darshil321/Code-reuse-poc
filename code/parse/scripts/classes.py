"""Classes in a script, with their methods."""

import re

from parse.nodes import comment_above
from parse.scripts.names import declared_name

PRIVATE = re.compile(r"(private|protected|#)")


def read_class(node, span, exported, doc, found):
    name = declared_name(node, found)
    found.add(name, "class", node, span, doc, exported)
    body = node.child_by_field_name("body")
    for member in body.named_children if body else ():
        if member.type == "method_definition":
            _method(member, exported, name, found)
        elif member.type == "public_field_definition":
            _field(member, exported, name, found)


def _method(node, exported, parent, found):
    name = found.text(node.child_by_field_name("name"))
    public = exported and not PRIVATE.match(found.text(node)) and name[0] != "#"
    if name != "constructor":
        found.add(name, "method", node, node, comment_above(node, found.source), public, parent)


def _field(node, exported, parent, found):
    value = node.child_by_field_name("value")
    if value is not None and value.type == "arrow_function":
        name = found.text(node.child_by_field_name("name"))
        found.add(name, "method", node, node, comment_above(node, found.source), exported, parent)
