"""The code of a file with imports that fit in its new place."""

from bring.feature.choose import source_of
from bring.feature.module_text import ELSEWHERE, module_text
from bring.pieces.narrow import is_type_only, replaced
from bring.pieces.statement import statements
from parse.file_kinds import COMPONENTS


def rewritten(work, file, ending):
    code, out, last = work.pieces[file].code, [], 0
    # the same bytes stand at the same places in the whole file and in its scripts alone
    whole = (work.there.raw(file) if file.endswith(COMPONENTS) else code).encode()
    for statement in statements(file, code):
        change = _new_import if statement.is_import else _new_mentions
        out += [whole[last : statement.start], change(work, file, statement, ending).encode()]
        last = statement.end
    return b"".join([*out, whole[last:]]).decode()


def _new_mentions(work, file, statement, ending):
    """`import('…')`, `export * from '…'` and `mock('…')` with their new paths."""

    def new_text(match):
        before, quote, module = match.groups()
        target = None if work.is_left(module) else work.there.resolve(file, module)
        path = work.places.get(target) or work.used_files().get(target)
        written = module_text(work.here, work.places[file], path, ending) if path else module
        return f"{before}{quote}{written}{quote}"

    return ELSEWHERE.sub(new_text, statement.text)


def _new_import(work, file, statement, ending):
    """The import with its new path. Names that now come from different files get an import each."""
    lines = _by_module(work, file, statement, ending)
    source = statement.node.child_by_field_name("source")
    if len(lines) == 1 and all(before == after for parts in lines.values() for before, after, _, _ in parts):
        quote = source.text[:1].decode()
        return replaced(statement, source, f"{quote}{next(iter(lines))}{quote}")
    head = "import type" if is_type_only(statement.node) else "import"
    end = ";\n" if any(child.type == ";" for child in statement.node.children) else "\n"
    imports = end.join(f"{head} {_clause(parts)} from '{module}'" for module, parts in lines.items())
    return replaced(statement, statement.node, imports, source)


def _by_module(work, file, statement, ending):
    """{new module: [(name before, name now, name in the file, text)]}"""
    lines = {}
    for module, name, local, text in statement.imports:
        source, new = source_of(work, file, module, name), name
        if source:
            path = source.file if source.is_here else work.places[source.file]
            module, new = module_text(work.here, work.places[file], path, ending), source.name or name
        lines.setdefault(module, []).append((name, new, local, text))
    return lines


def _clause(parts):
    """`Default, * as all, { type A, b as c }`"""
    alone = [local for _, name, local, _ in parts if name == "default"][:1]
    alone += [f"* as {local}" for _, name, local, _ in parts if name == "*"]
    named = [
        ("type " if text.startswith("type ") else "") + (name if name == local else f"{name} as {local}")
        for _, name, local, text in parts
        if name != "*" and (name != "default" or local not in alone)
    ]
    return ", ".join([*alone, *(["{ " + ", ".join(named) + " }"] if named else [])])
