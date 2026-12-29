"""bring_here: write code of another project into this one."""

import os

from agent import client
from agent.mcp.workplace import files_near, here, top_folder
from agent.texts.notes import to_sort_out
from agent.texts.pieces import along_code, taken, written
from bring.client_names import mentions
from bring.packages import missing_packages
from bring.writing import changed, inside, write


def bring_here(session, repo, project, symbol, to, changes, tests_to):
    """to, tests_to: where the code and its tests go. changes: [{old, new}], made in every file before it is written."""
    _check_projects(repo, project)
    root = top_folder()
    to, tests_to = inside(root, to), tests_to and inside(root, tests_to)
    piece = client.call(
        "take",
        repo=repo,
        project=project,
        symbol=symbol,
        to=to,
        tests_to=tests_to,
        leave=[change["old"] for change in changes],
        near=files_near(root, to),
    )
    parts = _changed_parts(piece, changes)
    missing = _missing(piece, parts, root, to)
    write(root, [(part["to"], part["code"]) for part in parts])
    return _report(session, piece, parts, missing, symbol)


def _check_projects(repo, project):
    if here() != repo:
        raise ValueError(f"bring_here writes into the project of this folder, and this folder is {here()}, not {repo}")
    if project == repo:
        raise ValueError("this is code of this project: import it")


def _changed_parts(piece, changes):
    """The files that are not there yet, with the agent's changes in them."""
    new = [part for part in piece["parts"] if not part["is_there"]]
    codes = changed([part["code"] for part in new], changes)
    return [{**part, "code": code, "lines": code.count("\n")} for part, code in zip(new, codes, strict=True)]


def _missing(piece, parts, root, to):
    """Packages that the code still imports after the changes and that are not installed here."""
    used = [module for module in piece["modules"] if any(module in part["code"] for part in parts)]
    return missing_packages(os.path.join(root, to), root, used)


def _report(session, piece, parts, missing, symbol):
    project = piece["project"]
    named = {part["to"]: lines for part in parts if (lines := mentions(part["code"], project))}
    files = written([*parts, *(part for part in piece["parts"] if part["is_there"])])
    report = f"Wrote from [{project}] {symbol}, with your changes:\n{files}\n{to_sort_out(piece, missing, named)}"
    if (project, symbol) in session.seen:
        return report
    session.seen.add((project, symbol))
    return f"{report}\n\nThe code before your changes:\n{taken(piece)}{along_code(piece)}"
