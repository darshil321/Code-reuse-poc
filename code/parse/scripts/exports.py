"""Every form of `export`."""

from parse.nodes import comment_above
from parse.scripts.declarations import read_declaration
from parse.scripts.names import FUNCTIONS, file_name, wrapped_name


def read_export(node, found):
    source, declaration = node.child_by_field_name("source"), node.child_by_field_name("declaration")
    if source is not None:
        _passed_on(node, source, found)
    elif declaration is not None:
        _declared(node, declaration, found)
    else:
        for child in node.named_children:
            _shared(child, node, found)


def _passed_on(node, source, found):
    """`export { a as b } from './c'`, or None for the names in `export * from './c'`."""
    listed = [part for child in node.named_children if child.type == "export_clause" for part in child.named_children]
    names = [_names(part, found) for part in listed if part.type == "export_specifier"]
    found.reexports.append((found.text(source).strip("'\"`"), names or None))


def _names(part, found):
    """(name in the file, name outside)"""
    name, alias = part.child_by_field_name("name"), part.child_by_field_name("alias")
    return found.text(name), found.text(alias or name)


def _declared(node, declaration, found):
    before = len(found.symbols)
    read_declaration(declaration, node, True, comment_above(node, found.source), found)
    if any(child.type == "default" for child in node.children) and len(found.symbols) > before:
        found.default = found.symbols[before]["name"]


def _shared(child, node, found):
    """One part of `export { a, b as default }`, `export default () => …` or `export default memo(Card)`."""
    if child.type == "export_clause":
        _listed(child, found)
    elif child.type in FUNCTIONS:
        found.default = file_name(found.path)
        found.add(found.default, "function", child, node, comment_above(node, found.source), True)
    elif child.type in ("identifier", "call_expression"):
        found.default = wrapped_name(child, found.source)
        found.shared.update([found.default] if found.default else [])


def _listed(clause, found):
    for part in clause.named_children:
        if part.child_by_field_name("name") is not None:
            name, outside = _names(part, found)
            found.shared.add(name)
            if outside == "default":
                found.default = name
