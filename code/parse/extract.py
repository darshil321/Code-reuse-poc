"""Everything the index needs to know about one file: its functions and types, what it calls, imports and shares."""

from parse.calls import calls
from parse.file_kinds import COMPONENTS, FAMILY, language_of
from parse.found import Found
from parse.others.go import read_go
from parse.others.java import read_java
from parse.others.python import read_python
from parse.readable import readable
from parse.scripts.names import file_name
from parse.scripts.read import read_script
from parse.table import calls as table_calls
from parse.table.languages import LANGUAGES
from parse.table.symbols import symbols
from parse.trees import parse

READERS = {"ts": read_script, "tsx": read_script, "go": read_go, "py": read_python, "java": read_java}


def extract(path, source):
    """None for a file in no known language."""
    language = language_of(path)
    if not language:
        return None
    source = readable(path, source)
    root = parse(path, source).root_node
    found = _by_table(language, root, source) if language in LANGUAGES else _with_imports(language, path, root, source)
    return {"path": path, "lang": FAMILY[language], **found}


def _by_table(language, root, source):
    called = table_calls.calls(language, root, source)
    return {"syms": symbols(language, root, source), "imports": [], "reexports": [], "default": None, "calls": called}


def _with_imports(language, path, root, source):
    found = Found(path, source)
    READERS[language](root, found)
    if path.endswith(COMPONENTS):
        found.add_component(file_name(path))
    return {
        "syms": found.symbols,
        "imports": found.imports,
        "reexports": found.reexports,
        "default": found.default,
        "calls": calls(language, root, source),
    }
