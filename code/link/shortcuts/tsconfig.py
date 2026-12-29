"""What a tsconfig.json says about shortcuts, together with the configs it extends."""

import os
from collections import namedtuple

from link.json_text import as_dict, as_texts
from link.paths import inside

MAX_EXTENDS = 20
# {name: files}, {text before *: [(text after *, files)]}, the lengths of these texts from long to short, folder or None
Rules = namedtuple("Rules", "exact wild lengths base")
NO_RULES = Rules({}, {}, (), None)


class Configs:
    def __init__(self, files, packages):
        self._files, self._packages, self._options, self._rules = files, packages, {}, {}

    def rules_of(self, path):
        if path not in self._rules:
            self._rules[path] = self._read(path)
        return self._rules[path]

    def _read(self, path):
        options, exact, wild = self._options_of(path, MAX_EXTENDS), {}, {}
        base = _target(path, *options["baseUrl"]) if "baseUrl" in options else None
        for name, (place, targets) in options.get("paths", {}).items():
            files = [_target(path, place if base is None else base, target) for target in targets]
            if "*" in name:
                before, after = name.split("*", 1)
                wild.setdefault(before, []).append((after, files))
            else:
                exact[name] = files
        return Rules(exact, wild, tuple(sorted({len(before) for before in wild}, reverse=True)), base)

    def _options_of(self, path, depth):
        """baseUrl and paths, each with the folder it counts from, own ones before extended ones."""
        if path in self._options:
            return self._options[path]
        self._options[path] = {}  # what a config gets that extends itself, over whatever detour
        content, home, options = self._files.json(path), os.path.dirname(path), {}
        for parent in dict.fromkeys(as_texts(content.get("extends"))) if depth else ():
            options = {**options, **self._options_of(self._extended(home, parent), depth - 1)}
        self._options[path] = {**options, **_own_options(content, home)}
        return self._options[path]

    def _extended(self, home, parent):
        """The file that `extends` means."""
        package = self._packages.split(parent)
        path = inside(home, parent) if parent.startswith(".") else inside(*package) if package else ""
        tried = (path, path + ".json", path + "/tsconfig.json")
        return next((name for name in tried if name in self._files.paths), path)


def _own_options(content, home):
    own, options = as_dict(content.get("compilerOptions")), {}
    if isinstance(own.get("baseUrl"), str):
        options["baseUrl"] = home, own["baseUrl"]
    if isinstance(own.get("paths"), dict):
        lists = ((name, targets) for name, targets in own["paths"].items() if isinstance(targets, list))
        options["paths"] = {name: (home, as_texts(targets)) for name, targets in lists}
    return options


def _target(config, place, target):
    """${configDir} is the folder of the config in use, also when a shared one it extends says so."""
    here = target.removeprefix("${configDir}")
    return inside(place, target) if here == target else inside(os.path.dirname(config), here.lstrip("/"))
