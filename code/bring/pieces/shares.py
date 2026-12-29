"""What a script shares with other files."""

from dataclasses import dataclass

from bring.pieces.statement import parsed
from parse.nodes import text_of
from parse.scripts.names import wrapped_name


@dataclass(frozen=True)
class Facts:
    shares: dict  # {name outside: name in the file}
    declares: frozenset
    imports: dict  # {name in the file: (module, name there)}
    passes_on: tuple  # (module, None for all of it or ((name there, name outside), ...))


def facts(path, text):
    """What a script exports, writes itself, imports and passes on."""
    src = text.encode()
    statements = parsed(path, src)
    passes_on = tuple(
        (text_of(source, src).strip("'\"`"), tuple(list_parts(statement)) if export_list(statement) else None)
        for statement in statements
        if statement.node.type == "export_statement" and (source := statement.node.child_by_field_name("source"))
    )
    imports = {
        local: (module, name)
        for statement in statements
        if statement.is_import
        for module, name, local, _ in statement.imports
        if local
    }
    return Facts(
        shares(statements, src),
        frozenset().union(*(statement.declares for statement in statements)),
        imports,
        passes_on,
    )


def shares(statements, src):
    """{name outside: name in the file} of everything that the file exports and does not only pass on."""
    shared = {}
    for statement in statements:
        node = statement.node
        if node.type == "export_statement" and node.child_by_field_name("source") is None:
            is_default = any(child.type == "default" for child in node.children)
            shared.update(_default(statement, src) if is_default else _named(statement))
    return shared


def _default(statement, src):
    wrapped = (wrapped_name(child, src) for child in statement.node.named_children)
    name = next(iter(statement.declares), None) or next(filter(None, wrapped), None)
    return {"default": name} if name else {}


def _named(statement):
    return {outside: name for name, outside in list_parts(statement)} or {name: name for name in statement.declares}


def list_parts(statement):
    """(name in the file, name outside) of `export { a, b as c }`."""
    listed = [child for child in statement.node.named_children if child.type == "export_clause"]
    found = []
    for part in listed[0].named_children if listed else ():
        if part.type == "export_specifier":
            name, alias = (part.child_by_field_name(field) for field in ("name", "alias"))
            found.append((name.text.decode(), (alias or name).text.decode()))
    return found


def export_list(statement):
    return any(child.type == "export_clause" for child in statement.node.named_children)
