"""Put a feature together: gather its files, give them places, and make their imports fit."""

import os
from dataclasses import dataclass, field

from bring.feature.gather import gather
from bring.feature.module_text import usual_ending
from bring.feature.places import set_places
from bring.feature.rewrite import rewritten
from bring.feature.work import Work
from bring.packages import is_own_file
from parse.file_kinds import COMPONENTS


@dataclass(frozen=True)
class Part:
    path: str  # in its own project
    to: str
    names: tuple  # nothing: the whole file
    code: str
    original: str  # with the imports it had there


@dataclass(frozen=True)
class Result:
    parts: tuple  # the asked piece first
    modules: tuple  # packages that the code imports
    used_here: dict = field(default_factory=dict)  # {name: file here} of what this project has word for word
    differs: dict = field(
        default_factory=dict
    )  # {name: file here} of what is called the same here and is something else
    left: tuple = ()  # (name, module) of what did not come
    runs: tuple = ()  # what the file of the asked piece does when it is loaded, which did not come


def bring_feature(there, here, exported, path, names, to, leave=(), tests=None, near=None, different=()):
    """there, here: the Files of both projects. exported: from a name to the files here that export it.

    names None: the whole file. leave: texts with imports that somebody else takes care of. tests: (file there, file here).
    near, different: see set_places().
    """
    work = Work(there, here, exported, leave)
    asked = _ask(work, path, names, to)
    if tests:
        work.wanted[tests[0]], work.places[tests[0]] = None, tests[1]
    gather(work)
    set_places(work, os.path.dirname(to), frozenset(near or ()), different)
    ending = usual_ending(here, to)
    parts = tuple(_part(work, file, ending) for file in work.pieces)
    return Result(parts, _modules(work), dict(work.used), dict(work.differs), tuple(work.left), work.pieces[asked].runs)


def _ask(work, path, names, to):
    """The file that is really meant: a barrel file only passes a name on."""
    origins = [work.there.origin(path, name) for name in names or ()]
    path = origins[0][0] if origins else path
    found = frozenset(name for _, name in origins)
    work.wanted[path] = found if found and None not in found else None
    work.places[path] = to
    return path


def _part(work, file, ending):
    original = work.there.raw(file) if file.endswith(COMPONENTS) else work.pieces[file].code
    names = tuple(sorted(work.wanted[file] or ()))
    return Part(file, work.places[file], names, rewritten(work, file, ending), original)


def _modules(work):
    """The packages that the code imports."""
    imports = [(file, module) for file, piece in work.pieces.items() for module, _ in piece.imports]
    outside = (module for file, module in imports if not work.there.resolve(file, module) and not is_own_file(module))
    return tuple(dict.fromkeys(outside))
