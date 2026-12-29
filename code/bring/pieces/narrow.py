"""Imports and exports with only the names that are needed."""

from bring.pieces.shares import export_list


def narrow_import(statement, used):
    """An import with only the names that are used, or None. One without names, `import './styles.css'`, is there for what it does."""
    kept = [part for part in statement.imports if part[2] in used or not part[2]]
    if not kept:
        return None
    clause = next((child for child in statement.node.named_children if child.type == "import_clause"), None)
    if len(kept) == len(statement.imports) or clause is None:
        return statement.text, kept
    alone = [part[3] for part in kept if part[1] == "default" or part[3].startswith("*")]
    named = [part[3] for part in kept if part[3] not in alone]
    return replaced(statement, clause, ", ".join([*alone, *(["{ " + ", ".join(named) + " }"] if named else [])])), kept


def narrow_export(statement, wanted):
    """`export { a, b }` with only the wanted names in it."""
    if not export_list(statement):
        return statement.text
    listed = next(child for child in statement.node.named_children if child.type == "export_clause")
    parts = [
        part.text.decode()
        for part in listed.named_children
        if part.type == "export_specifier" and part.child_by_field_name("name").text.decode() in wanted
    ]
    return ("export type { " if is_type_only(statement.node) else "export { ") + ", ".join(parts) + " }"


def is_type_only(node):
    """`import type { A } from …` and `export type { A }`."""
    return any(child.type == "type" for child in node.children)


def replaced(statement, node, text, last=None):
    """The text of a statement with something else in the place of one of its nodes, or of all from `node` to `last`."""
    code, start, end = (
        statement.text.encode(),
        node.start_byte - statement.start,
        (last or node).end_byte - statement.start,
    )
    return (code[:start] + text.encode() + code[end:]).decode()
