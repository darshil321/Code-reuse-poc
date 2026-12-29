"""What somebody who works on one project gets when they ask for code of their own or of another one."""
import hashlib
import os
import re
from pathlib import PurePosixPath

import bring
import extract
import feature
import trim


def digest(code):
    return hashlib.sha1(code.encode()).hexdigest()


def _file(project, path):
    text = project.source.raw(path) if path.endswith(feature.TEMPLATES) else "\n".join(project.source.lines(path))
    if not text:
        raise LookupError(f"no file {path} in {project.name}")
    return text


def _exports(index, repo, name):
    return [symbol.split("#")[0] for symbol in index.exported(repo, name)]


def _also(project, path, code):
    """What else the file exports."""
    return [row["name"] for row in project.rows if row["path"] == path and row["exported"] and not row["parent"]
            and not re.search(rf"\b{re.escape(row['name'])}\b", code)]


def tests_of(files, path):
    """The test file that is named after a file and imports it, or None."""
    stem = os.path.basename(os.path.dirname(path) if feature.bare(path).endswith("/index") else feature.bare(path))
    named = sorted(file for file in files.code if extract.TEST.search(file) and re.match(rf"{re.escape(stem)}[._-](test|spec)\.", os.path.basename(file)))
    return next((file for file in named if any(files.resolve(file, module) == path for module, _ in files.facts(file).imports.values())), None)


def _check_places(*places):
    for place in filter(None, places):
        if PurePosixPath(place).is_absolute() or ".." in PurePosixPath(place).parts:
            raise ValueError(f"{place!r} has to be written from the top of the project")
    if len({place.lower() for place in places}) < len(places):
        raise ValueError("the code and its tests cannot go to the same place")


def _brought(work, code_of, places, near):
    """The feature with the code of every part. A file that is there already is only used when it has the same code."""
    different = set()
    while True:
        result = work.bring(**places, near=near, different=different)
        codes = [code_of(part) for part in result.parts]
        asked = {places["to"], (places["tests"] or ("", ""))[1]}
        clash = {part.to for part, code in zip(result.parts, codes, strict=True) if part.to in near and part.to not in asked and near[part.to] != digest(code)}
        if not clash:
            return result, codes
        different |= clash


def _whole_feature(index, repo, project, path, name, to, leave, tests_to, near):
    """The asked code with all files it needs. Without `to` the code is as it is there, to be read."""
    there, here = index.projects[project].files, index.projects[repo].files
    tests = tests_of(there, path)
    pair = (tests, tests_to) if tests and tests_to else None
    work = feature.Feature(there, here, lambda one: _exports(index, repo, one))
    places = {"path": path, "names": (name,) if name else None, "to": to or path, "leave": leave, "tests": pair}
    result, codes = _brought(work, lambda part: trim.comments(part.path, part.code if to else part.original, project), places, near)
    parts = [{"path": part.path, "to": part.to, "names": list(part.names), "lines": code.count("\n"), "code": code, "is_there": part.to in near and part.to not in (to, tests_to)}
             for part, code in zip(result.parts, codes, strict=True)]
    return {
        "parts": parts, "modules": list(result.modules), "used_here": result.used_here, "differs": result.differs, "left": [list(one) for one in result.left], "runs": list(result.runs),
        "tests": {"path": tests, "lines": there.text(tests).count("\n")} if tests else None,
    }


def _one_file(index, repo, project, path, piece, code, to):
    """Code of a language whose imports do not say which file they mean: the agent has to look after them."""
    own = [{"module": module, "name": one, "there": index.exported(project, one, module)[:1], "here": index.exported(repo, one)[:2]}
           for module, one in piece.imports if bring.is_own_file(module)]
    return {
        "parts": [{"path": path, "to": to, "names": [], "lines": code.count("\n"), "code": code, "is_there": False}],
        "modules": list(dict.fromkeys(module for module, _ in piece.imports)), "own_files": own, "runs": list(piece.runs),
    }


def take(index, repo, project, symbol, to="", leave=(), tests_to="", near=None):
    """The code of path#name in `project`, or of a whole file, with all it needs from its own file.

    From another project it comes ready to be written into `repo`: `parts` holds every file, the first one goes to `to`, with
    imports that fit there. Of long comments only the first sentence comes along.
    leave: texts of imports that the caller replaces. tests_to: where its tests go. near: {path: digest} of the files that lie
    in the folder of `to` now, also of those that are not committed.
    """
    if to:
        _check_places(to, tests_to)
    path, _, name = symbol.partition("#")
    piece = bring.cut(path, _file(index.projects[project], path), name or None)
    code = piece.code if project == repo else trim.comments(path, piece.code, project)
    taken = {
        "project": project, "path": path, "commit": index.projects[project].source.sha, "code": code, "lines": code.count("\n"),
        "also": [] if path.endswith(feature.TEMPLATES) else _also(index.projects[project], path, code),
    }
    if project == repo:
        return taken
    if bring.is_script(path):
        return {**taken, **_whole_feature(index, repo, project, path, name, to, leave, tests_to, near or {})}
    return {**taken, **_one_file(index, repo, project, path, piece, code, to)}
