"""The names that a statement at the top of a file brings into being."""

from bring.pieces.imported import imported
from bring.pieces.kinds import BINDS, BLOCKS, IMPORTS
from bring.pieces.walk import names
from parse.nodes import text_of
from parse.scripts.names import FUNCTIONS, file_name


def declared(node, path, src):
    if path.endswith(".py") and node.type in BLOCKS:
        return _made_inside(node, src)
    inner = node.child_by_field_name("declaration") or node.child_by_field_name("definition") or node
    if inner.type in ("lexical_declaration", "variable_declaration"):
        return _assigned(inner, "variable_declarator", "name", src)
    if inner.type == "expression_statement" and path.endswith(".py"):
        return _assigned(inner, "assignment", "left", src)
    name = inner.child_by_field_name("name")
    if name is not None and inner.type not in IMPORTS:
        return frozenset([text_of(name, src)])
    return frozenset([file_name(path)]) if _is_nameless_default(node, inner) else frozenset()


def _assigned(node, kind, field, src):
    targets = [each.child_by_field_name(field) for each in node.named_children if each.type == kind]
    return frozenset().union(*(names(target, BINDS, src) for target in targets if target))


def _is_nameless_default(node, inner):
    """`export default () => …` and `export default class { … }`"""
    if node.type != "export_statement" or node.child_by_field_name("source") is not None:
        return False
    return inner is not node or any(child.type in FUNCTIONS for child in node.named_children)


def _made_inside(node, src):
    """The names that Python code gets from an `if` or `try` around imports, values and functions."""
    waiting, found = [node], set()
    while waiting:
        node = waiting.pop()
        if node.type in IMPORTS:
            found |= {local for _, _, local, _ in imported(node, src)}
        elif node.type == "assignment":
            found |= names(node.child_by_field_name("left"), BINDS, src)
        elif node.type in ("function_definition", "class_definition"):
            found.add(text_of(node.child_by_field_name("name"), src))
        else:
            waiting.extend(node.named_children)
    return frozenset(found)
