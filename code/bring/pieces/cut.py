"""Take functions out of a file, with everything they need from it and nothing else."""

from dataclasses import dataclass

from bring.pieces.kinds import CHANGING, IN_PIECES
from bring.pieces.narrow import narrow_export, narrow_import
from bring.pieces.needed import needed
from bring.pieces.shares import shares
from bring.pieces.statement import parsed

SHOWN = 80


class NotThere(LookupError):
    """The file has no such function."""


@dataclass(frozen=True)
class Piece:
    code: str
    imports: tuple  # (module, name) of everything the code imports, in the order of the file
    runs: tuple = ()  # what its file does when it is loaded and what stayed there


def cut(path, text, names=None):
    """`names` out of the file `text`, with the constants, types, helpers and imports they need. Without names: the whole file."""
    if not path.endswith(IN_PIECES):
        return Piece(text, ())
    src = text.encode()
    statements = parsed(path, src)
    if names is None:
        return Piece(text, tuple((module, one) for statement in statements for module, one, _, _ in statement.imports))
    wanted = _wanted(path, statements, [names] if isinstance(names, str) else names, src)
    chosen = needed(statements, wanted, src)
    kept = _kept(statements, chosen, wanted)
    imports = tuple((module, one) for _, _, parts in kept for module, one, _, _ in parts)
    return Piece(_joined(statements, kept, src), imports, _left_behind(statements, chosen))


def _wanted(path, statements, names, src):
    """What the asked names are called inside the file."""
    declared, outside = frozenset().union(*(statement.declares for statement in statements)), shares(statements, src)
    wanted = set()
    for name in names:
        local = next((one for one in (name, outside.get(name), name.split(".")[0]) if one in declared), None)
        if local is None:
            raise NotThere(f"nothing called {name!r} in {path}")
        wanted.add(local)
    return frozenset(wanted)


def _kept(statements, chosen, wanted):
    """(place, code, imports) of every statement that comes along."""
    used, kept = frozenset().union(*(statements[place].uses for place in chosen)), []
    for place, statement in enumerate(statements):
        if statement.is_import:
            narrowed = narrow_import(statement, used)
            kept += [(place, *narrowed)] if narrowed else []
        elif place in chosen:
            is_export = statement.node.type == "export_statement"
            kept.append((place, narrow_export(statement, wanted) if is_export else statement.text, statement.imports))
    return kept


def _joined(statements, kept, src):
    """The code, with the blank lines that were between two statements that are still neighbours."""
    out = [kept[0][1]] if kept else []
    for (last, _, _), (place, code, _) in zip(kept, kept[1:]):
        between = src[statements[last].end : statements[place].start].decode("utf8", "replace")
        both_imports = statements[place].is_import and statements[last].is_import
        are_neighbours = last == place - 1 and not between.strip()
        out += [between if are_neighbours else "\n" if both_imports else "\n\n", code]
    return "".join(out) + "\n"


def _left_behind(statements, chosen):
    """What the file does when it is loaded, as far as it does not come along: `register(x)`."""
    left = [statement for place, statement in enumerate(statements) if place not in chosen]
    calls = [statement.node.text for statement in left if statement.node.type in CHANGING and not statement.declares]
    return tuple(" ".join(text.decode("utf8", "replace").split())[:SHOWN] for text in calls)
