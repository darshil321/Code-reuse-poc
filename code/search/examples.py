"""Where a function is used already, and how it is imported there."""

import os

from parse.extract import extract
from parse.file_kinds import family_of


def example_call(project, symbol, near):
    """A place that really calls the function, as close as possible to the file being edited."""
    sure = """select src_file,line,confidence from edge where dst_symbol=? and kind='calls'
              and confidence!='guess' and src_file not like '%test%' limit 60"""
    anything = "select src_file,line,confidence from edge where dst_symbol=? limit 20"
    calls = project.query(sure, symbol) or project.query(anything, symbol)
    if not calls:
        return None
    file, line, certainty = max(calls, key=lambda call: len(os.path.commonprefix([call[0], near])))
    return f"{file}:{line or 1} ({certainty})"


def import_line(project, name, call):
    """How the file of an example call imports `name`, when that line works in any file of the project."""
    path = call.rpartition(":")[0] if call else ""
    if not family_of(path):
        return None
    source = "\n".join(project.source.lines(path)).encode()
    for module, there, local in extract(path, source)["imports"]:
        if there == local == name and not module.startswith("."):
            is_script = family_of(path) == "typescript"
            return f"import {{ {name} }} from '{module}'" if is_script else f"from {module} import {name}"
    return None
