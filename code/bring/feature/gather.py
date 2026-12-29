"""Which files of the other project have to come along."""

import re

from bring.feature.choose import fits, source_of
from bring.feature.module_text import ELSEWHERE, STAND_IN
from bring.pieces.cut import cut
from bring.pieces.statement import statements


def gather(work):
    """Start with the wanted files, and follow their imports until nothing is missing."""
    waiting = list(work.wanted)
    while waiting:
        file = waiting.pop(0)
        work.pieces[file] = cut(file, work.there.text(file), work.wanted[file])
        for target, name in _needs(work, file):
            if _is_new(work, target, name) and target not in waiting:
                waiting.append(target)


def _is_new(work, target, name):
    """Ask for one more name of a file. Returns whether that changes what is taken from it."""
    before = work.wanted.get(target, frozenset())
    after = None if name is None or before is None else before | {name}
    is_new = target not in work.wanted or after != before
    work.wanted[target] = after
    return is_new


def _needs(work, file):
    """(file, name) of what a piece takes from other files and that has to come along."""
    for statement in statements(file, work.pieces[file].code):
        yield from _imported(work, file, statement) if statement.is_import else _mentioned(work, file, statement)


def _imported(work, file, statement):
    for module, name, _, _ in statement.imports:
        source = source_of(work, file, module, name)
        if source and not source.is_here:
            yield source.file, source.name


def _mentioned(work, file, statement):
    """`import('…')`, `export * from '…'` and `mock('…')` mean a whole file. A stand-in for a file needs that file only if it comes."""
    for before, _, module in ELSEWHERE.findall(statement.text):
        target = _whole(work, file, module)
        is_stand_in = re.match(STAND_IN, before) and (target in work.wanted or target in work.used_files())
        if target and not is_stand_in:
            yield target, None


def _whole(work, file, module):
    target = None if work.is_left(module) else work.there.resolve(file, module)
    if target is None or target in work.wanted or fits(work, module.split("/")[-1], module):
        return target
    return None
