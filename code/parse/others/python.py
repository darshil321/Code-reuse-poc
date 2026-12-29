"""Python source files: functions and classes."""

from parse.nodes import clean_doc, comment_above
from parse.others.python_imports import read_imports

DEFINITIONS = ("function_definition", "class_definition", "decorated_definition")
BLOCKS = ("if_statement", "try_statement", "block", "else_clause", "except_clause")


def read_python(root, found):
    _read_block(root, found)
    read_imports(root, found)


def _read_block(block, found):
    for node in block.named_children:
        if node.type in DEFINITIONS:
            _definition(node, found)
        elif node.type in BLOCKS:
            _read_block(node, found)


def _definition(span, found, parent=None, public=True):
    """span: the definition with its decorators."""
    node = span.child_by_field_name("definition") if span.type == "decorated_definition" else span
    if node is None:
        return
    if node.type == "function_definition":
        _function(node, span, found, parent, public)
    elif node.type == "class_definition" and not parent:
        _class(node, span, found)


def _function(node, span, found, parent, public):
    name = found.text(node.child_by_field_name("name"))
    if parent and name.startswith("__"):
        return
    doc = _docstring(node, found) or comment_above(span, found.source)
    found.add(name, "method" if parent else "function", node, span, doc, public and not name.startswith("_"), parent)


def _class(node, span, found):
    name = found.text(node.child_by_field_name("name"))
    public = not name.startswith("_")
    found.add(name, "class", node, span, _docstring(node, found), public)
    for member in node.child_by_field_name("body").named_children:
        _definition(member, found, name, public)


def _docstring(node, found):
    body = node.child_by_field_name("body")
    first = body.named_children[0] if body and body.named_children else None
    if first is not None and first.type == "expression_statement" and first.named_children:
        first = first.named_children[0] if first.named_children[0].type == "string" else first
    if first is None or first.type != "string":
        return ""
    return clean_doc(found.text(first).strip("rbuf").strip("\"'"))
