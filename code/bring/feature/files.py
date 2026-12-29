"""The files of one project, and which of them an import means."""

import os
import threading

from bring.pieces.shares import facts
from link.json_text import read_json
from link.modules import Modules
from link.package_names import main_package
from parse.file_kinds import COMPONENTS, language_of
from parse.readable import readable

WHOLE_FILE = ("*", "")  # `import * as a` and `import './a'` need all of it


class Files:
    """Several threads may ask."""

    def __init__(self, paths, raw):
        """raw: from a path to the text of the file."""
        self.paths, self.raw, self._lock, self._facts = frozenset(paths), raw, threading.RLock(), {}
        self.code = {path for path in self.paths if language_of(path) in ("ts", "tsx")}
        self._modules = Modules(self.code, self.paths, self.text, self._packages())

    def _packages(self):
        """{name: folder} of the packages of this project."""
        folders = {}
        for path in sorted(self.paths):
            name = read_json(self.text(path)).get("name") if os.path.basename(path) == "package.json" else None
            if isinstance(name, str):
                folders.setdefault(name, []).append(os.path.dirname(path))
        found = {name: main_package(places) for name, places in folders.items()}
        return {name: folder for name, folder in found.items() if folder is not None}

    def text(self, path):
        """The code in a file. Outside of the scripts of a Vue or Svelte file there are blanks, as many as the bytes that stood there."""
        raw = self.raw(path)
        return readable(path, raw.encode()).decode() if path.endswith(COMPONENTS) else raw

    def resolve(self, file, module):
        with self._lock:
            return self._modules.resolve(file, module)

    def shortcut(self, file, path):
        with self._lock:
            return self._modules.shortcut(file, path)

    def facts(self, path):
        with self._lock:
            if path not in self._facts:
                self._facts[path] = facts(path, self.text(path))
            return self._facts[path]

    def origin(self, path, name, seen=()):
        """(file, name) of where `name`, imported from the file `path`, is written. Name None: the file as a whole is needed."""
        if name in WHOLE_FILE or (path, name) in seen:
            return path, None
        facts, seen = self.facts(path), (*seen, (path, name))
        local = facts.shares.get(name, name)
        if local in facts.declares:
            return path, name
        for module, there in _passed_by_name(facts, name, local):
            if target := self.resolve(path, module):
                return self.origin(target, there, seen)
        for module in (module for module, names in facts.passes_on if names is None):
            target = self.resolve(path, module)
            found = self.origin(target, name, seen) if target else (None, None)
            if found[1]:
                return found
        return path, None


def _passed_by_name(facts, name, local):
    """(module, name there) of every place that the file says it has a name from."""
    imported = [facts.imports[local]] if local in facts.imports else []
    listed = [(module, names) for module, names in facts.passes_on if names]
    return imported + [(module, there) for module, names in listed for there, outside in names if outside == name]
