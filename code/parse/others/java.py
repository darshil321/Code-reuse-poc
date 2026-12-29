"""Java source files."""

import re

from parse.nodes import comment_above

TYPES = ("class_declaration", "interface_declaration", "enum_declaration")
INNER_TYPES = ("class_declaration", "interface_declaration")


def read_java(root, found):
    for node in root.named_children:
        if node.type in TYPES:
            _class(node, found)
        elif node.type == "import_declaration":
            found.imports.append(_import(node, found))


def _class(node, found, is_inner=False):
    """Of a class inside another only the methods count."""
    name = found.text(node.child_by_field_name("name"))
    public = "public" in found.text(node)[:200].split("{")[0]
    if not is_inner:
        found.add(name, "class", node, node, comment_above(node, found.source), public)
    body = node.child_by_field_name("body")
    for member in body.named_children if body else ():
        if member.type == "method_declaration":
            _method(member, found, name, public)
        elif member.type in INNER_TYPES:
            _class(member, found, is_inner=True)


def _method(node, found, parent, public):
    name, head = found.text(node.child_by_field_name("name")), found.text(node).split("{")[0]
    found.add(name, "method", node, node, comment_above(node, found.source), public and "public" in head, parent)


def _import(node, found):
    path = re.sub(r"^import\s+(static\s+)?|;$", "", found.text(node).strip()).strip()
    package, name = path.rsplit(".", 1)[0], path.rsplit(".", 1)[-1]
    return package, name, name
