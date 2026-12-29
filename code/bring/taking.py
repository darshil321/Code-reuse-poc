"""What somebody who works on one project gets when they ask for code of their own or of another one."""

import re
from pathlib import PurePosixPath

from bring.packages import is_own_file
from bring.pieces.cut import cut
from bring.pieces.kinds import is_script
from bring.trim import shortened
from bring.whole_feature import whole_feature
from parse.file_kinds import COMPONENTS


def take(index, repo, project, symbol, to="", leave=(), tests_to="", near=None):
    """The code of path#name in `project`, or of a whole file, with all it needs from its own file.

    From another project it comes ready to be written into `repo`: `parts` holds every file, the first one goes to `to`, with
    imports that fit there. Of long comments only the first sentence comes along.
    leave: texts of imports that the caller replaces. tests_to: where its tests go. near: {path: digest} of the files next to `to`.
    """
    if to:
        _check_places(to, tests_to)
    path, _, name = symbol.partition("#")
    source = index.projects[project]
    piece = cut(path, _file(source, path), name or None)
    code = piece.code if project == repo else shortened(path, piece.code, project)
    taken = {
        "project": project,
        "path": path,
        "commit": source.source.sha,
        "code": code,
        "lines": code.count("\n"),
        "also": [] if path.endswith(COMPONENTS) else _also(source, path, code),
    }
    if project == repo:
        return taken
    if is_script(path):
        return {**taken, **whole_feature(index, repo, project, path, name, to, leave, tests_to, near or {})}
    return {**taken, **_one_file(index, repo, project, path, piece, code, to)}


def _check_places(*places):
    for place in filter(None, places):
        if PurePosixPath(place).is_absolute() or ".." in PurePosixPath(place).parts:
            raise ValueError(f"{place!r} has to be written from the top of the project")
    if len({place.lower() for place in places}) < len(places):
        raise ValueError("the code and its tests cannot go to the same place")


def _file(project, path):
    text = project.source.raw(path) if path.endswith(COMPONENTS) else "\n".join(project.source.lines(path))
    if not text:
        raise LookupError(f"no file {path} in {project.name}")
    return text


def _also(project, path, code):
    """What else the file exports."""
    shared = [row["name"] for row in project.rows if row["path"] == path and row["exported"] and not row["parent"]]
    return [name for name in shared if not re.search(rf"\b{re.escape(name)}\b", code)]


def _one_file(index, repo, project, path, piece, code, to):
    """Code of a language whose imports do not say which file they mean: the agent has to look after them."""
    own = [
        {
            "module": module,
            "name": one,
            "there": index.exported(project, one, module)[:1],
            "here": index.exported(repo, one)[:2],
        }
        for module, one in piece.imports
        if is_own_file(module)
    ]
    return {
        "parts": [{"path": path, "to": to, "names": [], "lines": code.count("\n"), "code": code, "is_there": False}],
        "modules": list(dict.fromkeys(module for module, _ in piece.imports)),
        "own_files": own,
        "runs": list(piece.runs),
    }
