"""Where a function is used already, how it is imported there, and what an import can mean."""

import os

from parse.extract import extract
from parse.file_kinds import family_of
from parse.scripts.names import file_name


def example_call(project, symbol, near):
    """A place that really calls the function, as close as possible to the file being edited."""
    calls = project.calls_of(symbol)
    if not calls:
        return None
    file, line, certainty = max(calls, key=lambda call: len(os.path.commonprefix([call[0], near])))
    return f"{file}:{line or 1} ({certainty})"


def import_line(project, name, call):
    """How the file of an example call imports `name`, when that line works in any file of the project."""
    path = call.rpartition(":")[0] if call else ""
    if not family_of(path) or not project.at_hand:
        return None
    source = "\n".join(project.at_hand.lines(path)).encode()
    for module, there, local in extract(path, source)["imports"]:
        if there == local == name and not module.startswith("."):
            is_script = family_of(path) == "typescript"
            return f"import {{ {name} }} from '{module}'" if is_script else f"from {module} import {name}"
    return None


def meant_by(rows, name, module):
    """path#name of the rows that an import of `name` from `module` can mean, best first."""
    end = module.rstrip("/").split("/")[-1]

    def is_meant(row):
        is_default = name == "default" and end and file_name(row["path"]) == end
        return row["exported"] and not row["in_test_dir"] and (row["name"] == name or is_default)

    found = [row for row in rows if is_meant(row)]
    found.sort(key=lambda row: (file_name(row["path"]) != end, -row["users"]))
    return [f"{row['path']}#{row['name']}" for row in found]
