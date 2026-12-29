"""A link for every call whose function is known."""

import re

from indexing.graph import Edge
from indexing.links.callee import find_callee

SEPARATOR = re.compile(r"\?\.|\.|::")


def link_calls(graph, targets, file, bindings):
    source, seen = graph.inventory.component_of(file["path"]), set()
    for called, line, byte in file["calls"]:
        target, how = find_callee(targets, file, bindings, SEPARATOR.split(called))
        if not target:
            graph.outcomes["call_unresolved"] += 1
            continue
        caller = _caller(file["syms"], byte)
        if caller == target or (caller, target) in seen:
            continue
        seen.add((caller, target))
        graph.outcomes[f"call_{how}"] += 1
        confidence = "guess" if how == "name_only" else "resolved"
        place = graph.component_of_symbol(target)
        graph.edges.append(Edge("calls", source, file["path"], caller, target, place, how, confidence, line))


def _caller(symbols, byte):
    """The function around a call; the class only when it is in none."""
    caller = None
    for symbol in symbols:
        if symbol["b0"] <= byte < symbol["b1"] and (caller is None or symbol["kind"] != "class"):
            caller = symbol["id"]
    return caller
