"""What each import of a file stands for."""

from collections import namedtuple

from indexing.graph import Edge

Place = namedtuple("Place", "kind path")  # a whole "file" or "dir"
Meaning = namedtuple("Meaning", "symbol place outcome", defaults=(None, None, None))
RESOLVED, EXTERNAL, FAILED = "imp_resolved", "imp_external", "imp_failed"


def link_imports(graph, targets, file):
    """{local name: the number of a symbol, or a Place}. Adds a link for every symbol."""
    bindings = {}
    for module, name, local in file["imports"]:
        meaning = FOLLOW[file["lang"]](targets, file["path"], module, name, local)
        if meaning.outcome:
            graph.outcomes[meaning.outcome] += 1
        if meaning.symbol or meaning.place:
            bindings[local] = meaning.symbol or meaning.place
        if meaning.symbol:
            graph.edges.append(_edge(graph, file["path"], meaning.symbol))
    return bindings


def _edge(graph, path, symbol):
    source, target = graph.inventory.component_of(path), graph.component_of_symbol(symbol)
    return Edge("imports", source, path, None, symbol, target, "import", "resolved", None)


def _script(targets, path, module, name, local):
    target = targets.modules.resolve(path, module)
    if not target:
        is_ours = module.startswith(".") or targets.modules.is_own(module)
        return Meaning(outcome=FAILED if is_ours else EXTERNAL)
    if name == "*":
        return Meaning(place=Place("file", target), outcome=RESOLVED)
    found = targets.exports.find(target, "default" if name == "=" else name)
    if name == "default":
        found = found or targets.exports.find(target, local)
    whole_file = Place("file", target) if name == "=" and not found else None
    return Meaning(found, whole_file, RESOLVED)


def _go(targets, path, module, name, local):
    folder = targets.go.folder_of(module)
    return Meaning(outcome=EXTERNAL) if folder is None else Meaning(place=Place("dir", folder), outcome=RESOLVED)


def _python(targets, path, module, name, local):
    target = targets.python.file_of(path, module)
    if name == "*":
        return Meaning(place=Place("file", target) if target else None)
    if target:
        return Meaning(targets.python.symbol(targets.symbols.by_file, target, name), None, RESOLVED)
    target = targets.python.file_of(path, f"{module}.{name}")  # `from package import module`
    return Meaning(place=Place("file", target), outcome=RESOLVED) if target else Meaning(outcome=EXTERNAL)


def _java(targets, path, module, name, local):
    known, folder = targets.symbols.java_classes.get(name), module.replace(".", "/")
    if not known:
        return Meaning()
    found = next((number for number in known if folder in targets.symbols.file_of(number)["path"]), None)
    return Meaning(found, None, RESOLVED if found else EXTERNAL)


FOLLOW = {"typescript": _script, "go": _go, "python": _python, "java": _java}
