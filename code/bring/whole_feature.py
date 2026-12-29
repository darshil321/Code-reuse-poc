"""The asked code with all files it needs, ready to be written into another project."""

import hashlib

from bring.feature.feature import bring_feature
from bring.tests_along import tests_of
from bring.trim import shortened


def digest(code):
    return hashlib.sha1(code.encode()).hexdigest()


def whole_feature(index, repo, project, path, name, to, leave, tests_to, near):
    """Without `to` the code is as it is there, to be read."""
    there, here = index.projects[project].files, index.projects[repo].files
    tests = tests_of(there, path)

    def bring(different):
        return bring_feature(
            there,
            here,
            lambda one: _files_exporting(index, repo, one),
            path,
            (name,) if name else None,
            to or path,
            leave=leave,
            tests=(tests, tests_to) if tests and tests_to else None,
            near=near,
            different=different,
        )

    result, codes = _without_clashes(
        bring, lambda part: part.code if to else part.original, project, near, {to or path, tests_to}
    )
    return {
        "parts": [_described(part, code, near, (to, tests_to)) for part, code in zip(result.parts, codes, strict=True)],
        "modules": list(result.modules),
        "used_here": result.used_here,
        "differs": result.differs,
        "left": [list(one) for one in result.left],
        "runs": list(result.runs),
        "tests": {"path": tests, "lines": there.text(tests).count("\n")} if tests else None,
    }


def _files_exporting(index, repo, name):
    return [symbol.split("#")[0] for symbol in index.exported(repo, name)]


def _without_clashes(bring, code_of, project, near, asked):
    """(the feature, the code of every part). A file that is there already is only used when it has the same code."""
    different = set()
    while True:
        result = bring(different)
        codes = [shortened(part.path, code_of(part), project) for part in result.parts]
        clash = {
            part.to
            for part, code in zip(result.parts, codes, strict=True)
            if part.to in near and part.to not in asked and near[part.to] != digest(code)
        }
        if not clash:
            return result, codes
        different |= clash


def _described(part, code, near, asked):
    is_there = part.to in near and part.to not in asked
    names, lines = list(part.names), code.count("\n")
    return {"path": part.path, "to": part.to, "names": names, "lines": lines, "code": code, "is_there": is_there}
