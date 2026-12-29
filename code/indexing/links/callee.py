"""Which function a call means, as far as the text can tell."""

import os

from indexing.links.imports import Place

MOST_NAMESAKES, SHORTEST_GUESS = 3, 6  # a method is guessed by its name only when that name is rare and long


def find_callee(targets, file, bindings, parts):
    """(number of a symbol or None, how it was found)"""
    if len(parts) == 1:
        return _by_name(targets, file, bindings, parts[0])
    found, how = _by_owner(targets, file, bindings.get(parts[-2]), parts[-2], parts[-1])
    return (found, how) if found else _by_rare_name(targets, parts[-1])


def _by_name(targets, file, bindings, name):
    """`price()`"""
    here = targets.symbols.by_file[file["path"]]
    if isinstance(bindings.get(name), int):
        return bindings[name], "import"
    if name in here:
        return here[name], "same_file"
    if file["lang"] == "go":
        return targets.symbols.go_packages.get(os.path.dirname(file["path"]), {}).get(name), "same_package"
    return None, None


def _by_owner(targets, file, owner, written, name):
    """`money.price()`. owner: what `money` stands for. written: the text `money`."""
    symbols = targets.symbols
    if isinstance(owner, Place):
        return _in_place(targets, file, owner, name), "import"
    methods = symbols.methods.get(name, {})
    if owner is not None and symbols.symbol(owner)["kind"] == "class":
        return methods.get((symbols.file_of(owner)["path"], symbols.symbol(owner)["name"])), "import"
    if written in ("this", "self"):
        return next((number for (path, _), number in methods.items() if path == file["path"]), None), "same_file"
    return None, None


def _in_place(targets, file, place, name):
    if place.kind == "dir":
        return targets.symbols.go_packages[place.path].get(name)
    if file["lang"] == "typescript":
        return targets.exports.find(place.path, name)
    return targets.symbols.by_file[place.path].get(name)


def _by_rare_name(targets, name):
    methods = targets.symbols.methods.get(name, {})
    if 1 <= len(methods) <= MOST_NAMESAKES and len(name) >= SHORTEST_GUESS:
        return next(iter(methods.values())), "name_only"
    return None, None
