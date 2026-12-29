"""The tests that belong to a piece of code."""

import os
import re

from bring.feature.module_text import bare
from parse.file_kinds import TEST


def tests_of(files, path):
    """The test file that is named after a file and imports it, or None."""
    stem = os.path.basename(os.path.dirname(path) if bare(path).endswith("/index") else bare(path))
    has_its_name = re.compile(rf"{re.escape(stem)}[._-](test|spec)\.")
    named = sorted(file for file in files.code if TEST.search(file) and has_its_name.match(os.path.basename(file)))
    return next((file for file in named if _imports(files, file, path)), None)


def _imports(files, file, path):
    return any(files.resolve(file, module) == path for module, _ in files.facts(file).imports.values())
