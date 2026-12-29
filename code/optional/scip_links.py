"""Links between functions as SCIP sees them. A link is (file, function that uses, function that is used)."""

import re
from collections import defaultdict

CALL = re.compile(r"[\w$]+\s*(<[^()]*>)?\s*\(")


def read_references(connection, references, root):
    """(all links, {link: line} of the calls among them, how many references lead to something that is not stored)."""
    around, at = _places(connection)
    links, calls, unknown, sources = set(), {}, 0, {}
    with open(references) as handle:
        for entry in handle:
            file, line, column, target_file, target_line = entry.rstrip("\n").split("\t")
            line, column, target = int(line), int(column), at.get((target_file, int(target_line)))
            user = _innermost(around.get(file, ()), line)
            if target is None:
                unknown += 1
            elif user != target:
                links.add((file, user, target))
                if _is_call(_source(sources, root, file), line, column):
                    calls.setdefault((file, user, target), line)
    return links, calls, unknown


def _places(connection):
    """({file: [(first line, last line, function)]}, {(file, first line): function})"""
    around, at = defaultdict(list), {}
    for number, path, first, last in connection.execute("select id,path,line,end_line from symbol"):
        around[path].append((first, last, number))
        at[(path, first)] = number
    return around, at


def _innermost(functions, line):
    inside = [(last - first, number) for first, last, number in functions if first <= line <= last]
    return min(inside, key=lambda one: one[0])[1] if inside else None


def _source(sources, root, file):
    if file not in sources:
        try:
            with open(f"{root}/{file}", encoding="utf8", errors="replace") as handle:
                sources[file] = handle.read().split("\n")
        except OSError:
            sources[file] = []
    return sources[file]


def _is_call(lines, line, column):
    """`price(…)`, `price<Money>(…)` or `<Price …`"""
    text = lines[line - 1] if line <= len(lines) else ""
    return bool(CALL.match(text[column:])) or (column > 0 and text[column - 1 : column] == "<")
