"""Where each imported name is taken from: this project, or the other one."""

from collections import namedtuple

from bring.compare.same import same
from bring.feature.files import WHOLE_FILE
from bring.packages import is_own_file

MOST_FILES, MOST_LINES = 15, 2000
Source = namedtuple("Source", "is_here file name")


def source_of(work, file, module, name):
    """The Source of a name that `file` imports, or None when its import stays as it is."""
    target = work.there.resolve(file, module)
    if target is None and not work.is_left(module) and is_own_file(module):
        work.left[(name or module, module)] = True
    if target is None or work.is_left(module):
        return None
    origin = work.there.origin(target, name)
    if origin not in work.chosen:
        work.chosen[origin] = _choose(work, *origin, name, module)
    if work.chosen[origin] is None:
        work.left[(name or module, module)] = True
    return work.chosen[origin]


def _choose(work, target, name, asked, module):
    local = name and work.there.facts(target).shares.get(name, name)
    if local and target not in work.places:
        for place in work.exported(local):
            outside = _shared_as(work.here, place, local)
            if same(work.there, work.here, ((target, name), (place, outside))):
                work.used[local] = place
                return Source(True, place, outside)
            work.differs.setdefault(local, place)
    if target in work.wanted or fits(work, module if asked in (*WHOLE_FILE, "default") else asked, module):
        return Source(False, target, name)
    return None


def _shared_as(files, place, local):
    """Under which name a file exports what it calls `local`."""
    shares = files.facts(place).shares
    if shares.get(local) == local:
        return local
    return next((outside for outside, name in shares.items() if name == local), local)


def fits(work, name, module):
    """Whether one more file may come along. What does not fit is reported."""
    lines = sum(piece.code.count("\n") for piece in work.pieces.values())
    if len(work.wanted) < MOST_FILES and lines < MOST_LINES:
        return True
    work.left[(name, module)] = True
    return False
