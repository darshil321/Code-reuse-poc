"""Whether two functions of two projects do the same."""

from bring.compare.tokens import tokens
from bring.packages import is_own_file
from bring.pieces.cut import NotThere, cut
from bring.pieces.statement import statements


def same(there, here, asked, seen=()):
    """asked: ((file, name) there, (file, name) here). What the two import has to be the same too."""
    if asked in seen:
        return True
    (path, name), (place, local) = asked
    if name is None or local is None:
        return False
    try:
        mine, yours = cut(path, there.text(path), [name]).code, cut(place, here.text(place), [local]).code
    except NotThere:
        return False
    my_imports, your_imports = _imports(path, mine), _imports(place, yours)
    if my_imports.keys() != your_imports.keys() or tokens(path, mine) != tokens(place, yours):
        return False
    return all(
        _same_import(there, here, (path, *my_imports[one]), (place, *your_imports[one]), (*seen, asked))
        for one in my_imports
    )


def _imports(path, code):
    """{name in the file: (module, name there)}; an import without names stands under its module."""
    parts = [part for statement in statements(path, code) for part in statement.imports]
    return {local or module: (module, name) for module, name, local, _ in parts}


def _same_import(there, here, mine, yours, seen):
    """mine, yours: (file, module, name there)"""
    files = there.resolve(mine[0], mine[1]), here.resolve(yours[0], yours[1])
    if files == (None, None):
        return mine[1:] == yours[1:] and not is_own_file(mine[1])
    if None in files:
        return False
    return same(there, here, (there.origin(files[0], mine[2]), here.origin(files[1], yours[2])), seen)
