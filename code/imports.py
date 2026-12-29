"""From an import in a TypeScript or JavaScript file to the file of this repo that it means.

Besides relative paths there are four other ways to write one: shortcuts from tsconfig.json (`@/lib/price`), names of the
repo's own packages, private names of a package (`#db`), and the shortcuts a framework brings along without a tsconfig.
Every answer is a file that exists, so a wrong guess costs a lookup, not a wrong link.
"""
import json
import os
import re
from collections import namedtuple

ENDINGS = (".ts", ".tsx", ".js", ".jsx", ".mts", ".mjs", ".cts", ".cjs", "/index.ts", "/index.tsx", "/index.js", "/index.jsx", ".d.ts")
SOURCES = (".ts", ".tsx", ".mts", ".cts")
BUILT = re.compile(r"\.([cm]?)jsx?$")
# A string or comment that never ends goes on to the end of the file: giving up on it and starting over at the next quote
# would take hours in a file made for that.
STRING = r'("(?:\\.|[^"\\])*+(?:"|\\?\Z))'
STRING_OR_COMMENT = re.compile(STRING + r"|//[^\n]*|/\*.*?(?:\*/|\Z)", re.S)
STRING_OR_LAST_COMMA = re.compile(STRING + r"|,(?=\s*+[}\]])", re.S)
FROM_HERE = re.compile(r"(workspace|file|link|portal):|\*$")  # the version that a package in the same repo is asked for with
CONFIG = re.compile(r"^(tsconfig|jsconfig)([\w.-]*)\.json$")
CONDITIONS = ("source", "development", "types", "import", "module", "require", "node", "browser", "default")
BUILD_FOLDERS = re.compile(r"^(dist|build|lib|out)(/(esm|cjs|es|types))?/")
USUAL = {"@/": ("src", "app", ""), "~/": ("app", "src", ""), "~~/": ("",), "@@/": ("",), "$lib/": ("src/lib",)}
MAX_EXTENDS = 20
MAX_CONFIG_CHARS = 1_000_000
MAX_CONDITIONS = 10  # an entry of `exports` can have conditions inside conditions
EXAMPLE = re.compile(r"(^|/)(examples?|samples?|demos?|fixtures?|templates?|__\w+__|tests?|e2e|playground)(/|$)")

# {name: files}, {text before *: [(text after *, files)]}, the lengths of these texts from long to short, folder or None
Rules = namedtuple("Rules", "exact wild lengths base")
NO_RULES = Rules({}, {}, (), None)


def read_json(text):
    """A JSON object with the comments and trailing commas that tsconfig.json may have; {} when it is something else."""
    def keep_strings(match):
        return match.group(1) or ""

    if len(text) > MAX_CONFIG_CHARS:
        return {}
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        plain = STRING_OR_COMMENT.sub(keep_strings, text.removeprefix("\ufeff"))
        try:
            value = json.loads(STRING_OR_LAST_COMMA.sub(keep_strings, plain))
        except (ValueError, RecursionError):
            return {}
    return value if isinstance(value, dict) else {}


def main_package(folders, comes_from_outside=False):
    """Of the folders whose package.json gives the same name, the one that an import of that name means. None when unclear.

    comes_from_outside: the repo gets a package of that name from npm, so one among its test files is a stand-in.
    """
    real = [folder for folder in folders if not EXAMPLE.search(folder)] or ([] if comes_from_outside else folders)
    if not real:
        return None
    first = min(real, key=lambda folder: (folder.count("/") + bool(folder), folder))
    inside = all(folder == first or not first or folder.startswith(first + "/") for folder in real)
    return first if inside else None


def _dict(value):
    return value if isinstance(value, dict) else {}


def _texts(value):
    return [text for text in value if isinstance(text, str)] if isinstance(value, list) else [value] if isinstance(value, str) else []


def _inside(folder, path):
    joined = os.path.normpath(os.path.join(folder, path))
    return "" if joined == "." else joined


def from_outside(manifest):
    """The packages that a package.json gets from npm, not from a folder of the same repo."""
    fields = (_dict(manifest.get(field)) for field in ("dependencies", "devDependencies", "peerDependencies"))
    return {name for field in fields for name, wanted in field.items() if isinstance(wanted, str) and not FROM_HERE.match(wanted)}


def _targets(value, depth=MAX_CONDITIONS):
    """Every file an entry of `exports` or `imports` may mean, the source first and the built file last."""
    if not depth:
        return []
    if isinstance(value, dict):
        known = [value[condition] for condition in CONDITIONS if condition in value]
        others = [target for condition, target in value.items() if condition not in CONDITIONS]
        return [text for target in known + others for text in _targets(target, depth - 1)]
    if isinstance(value, list):
        return [text for target in value for text in _targets(target, depth - 1)]
    return _texts(value)


def _ancestors(folder):
    while folder and folder != os.path.dirname(folder):
        yield folder
        folder = os.path.dirname(folder)
    yield ""


def _match(patterns, name):
    """The entry of {pattern: value} for a name, longest pattern first, as (value, what the * stands for)."""
    if name in patterns:
        return patterns[name], ""
    for pattern in sorted((key for key in patterns if key.count("*") == 1), key=len, reverse=True):
        before, after = pattern.split("*")
        if len(name) >= len(before) + len(after) and name.startswith(before) and name.endswith(after):
            return patterns[pattern], name[len(before) : len(name) - len(after)]
    return None, ""


class Modules:
    def __init__(self, files, paths, read, packages):
        """files: the ones with code. paths: all files of the repo. read: path to text. packages: {name: folder}."""
        self._files, self._paths, self._read, self._packages = files, paths, read, packages
        self._configs, self._parsed, self._extends, self._rules, self._found = {}, {}, {}, {}, {}
        for path in sorted(paths, key=lambda path: (os.path.basename(path) not in ("tsconfig.json", "jsconfig.json"), path)):
            if CONFIG.match(os.path.basename(path)):
                self._configs.setdefault(os.path.dirname(path), []).append(path)

    def resolve(self, file, module):
        """The file that `module` means inside `file`, or None when it is not part of this repo."""
        key = os.path.dirname(file), module
        if key not in self._found:
            self._found[key] = self._resolve(*key)
        return self._found[key]

    def shortcut(self, file, path):
        """How `file` can import the file `path` with a shortcut such as `@/lib/price`, or None."""
        bare = re.sub(r"(/index)?(\.d)?\.\w+$", "", path)
        for place in _ancestors(os.path.dirname(file)):
            rules = [rules for rules in map(self._rules_of, self._configs.get(place, ())) if rules != NO_RULES]
            found = [f"{before}{bare[len(start) : len(bare) - len(end)]}{after}" for each in rules for before, patterns in each.wild.items() if before
                     for after, targets in patterns for start, _, end in (target.partition("*") for target in targets)
                     if bare.startswith(start) and bare.endswith(end)]
            if rules:
                return next((module for module in sorted(found, key=len) if self.resolve(file, module) == path), None)
        return None

    def is_own(self, module):
        return self._package(module) is not None

    def _resolve(self, folder, module):
        if module.startswith("."):
            return self._file(_inside(folder, module))
        found, is_shortcut = self._by_shortcut(folder, module)
        found = found or self._by_private_name(folder, module) or self._by_package(module)
        return found if found or is_shortcut else self._by_habit(folder, module)

    def _file(self, path):
        path = os.path.normpath(path)
        source = BUILT.sub("", path)  # `./price.js` is price.ts before the build
        written = [source + ending for ending in SOURCES] if source != path else []
        return next((name for name in (path, *written, *(path + ending for ending in ENDINGS)) if name in self._files), None)

    def _first(self, paths):
        return next((file for file in map(self._file, paths) if file), None)

    def _json(self, path):
        if path not in self._parsed:
            self._parsed[path] = read_json(self._read(path)) if path in self._paths else {}
        return self._parsed[path]

    # shortcuts

    def _by_shortcut(self, folder, module):
        """(file or None, whether the module is written like a shortcut that a config defines).

        The nearest folder with a config that says anything about shortcuts decides, as it does for TypeScript: `@/env` that
        is missing in one app is not the `env` of another.
        """
        for place in _ancestors(folder):
            rules = [rules for rules in map(self._rules_of, self._configs.get(place, ())) if rules != NO_RULES]
            if rules:
                answers = [self._apply(each, module) for each in rules]
                return next((file for file, _ in answers if file), None), any(fits for _, fits in answers)
        return None, False

    def _apply(self, rules, module):
        fits = [(rules.exact[module], "")] if module in rules.exact else []
        for length in rules.lengths:
            for after, targets in rules.wild.get(module[:length], ()):
                if module.endswith(after) and len(module) >= length + len(after):
                    fits.append((targets, module[length : len(module) - len(after)]))
        # the pattern that fits best decides; `*` stands for "anything", so it says nothing about the module
        best = next((self._first(target.replace("*", middle, 1) for target in targets) for targets, middle in fits), None)
        if best is None and rules.base is not None:
            best = self._file(_inside(rules.base, module))
        return best, any(middle != module for _, middle in fits)

    def _rules_of(self, path):
        if path not in self._rules:
            options, exact, wild = self._options(path, MAX_EXTENDS), {}, {}
            base = self._target(path, *options["baseUrl"]) if "baseUrl" in options else None
            for name, (place, targets) in options.get("paths", {}).items():
                files = [self._target(path, place if base is None else base, target) for target in targets]
                if "*" in name:
                    before, after = name.split("*", 1)
                    wild.setdefault(before, []).append((after, files))
                else:
                    exact[name] = files
            self._rules[path] = Rules(exact, wild, tuple(sorted({len(before) for before in wild}, reverse=True)), base)
        return self._rules[path]

    @staticmethod
    def _target(config, place, target):
        """${configDir} is the folder of the config in use, also when a shared one it extends says so."""
        here = target.removeprefix("${configDir}")
        return _inside(place, target) if here == target else _inside(os.path.dirname(config), here.lstrip("/"))

    def _options(self, path, depth):
        """baseUrl and paths, each with the folder it counts from, own ones before extended ones."""
        if path in self._extends:
            return self._extends[path]
        self._extends[path] = {}  # what a config gets that extends itself, over whatever detour
        content, home, options = self._json(path), os.path.dirname(path), {}
        for parent in dict.fromkeys(_texts(content.get("extends"))) if depth else ():
            options = {**options, **self._options(self._extended(home, parent), depth - 1)}
        own = _dict(content.get("compilerOptions"))
        if isinstance(own.get("baseUrl"), str):
            options = {**options, "baseUrl": (home, own["baseUrl"])}
        if isinstance(own.get("paths"), dict):
            options = {**options, "paths": {name: (home, _texts(targets)) for name, targets in own["paths"].items() if isinstance(targets, list)}}
        self._extends[path] = options
        return options

    def _extended(self, home, parent):
        package = self._package(parent)
        path = _inside(home, parent) if parent.startswith(".") else _inside(*package) if package else ""
        return next((name for name in (path, path + ".json", path + "/tsconfig.json") if name in self._paths), path)

    # packages

    def _package(self, module):
        """(folder, path inside it) for a module of one of the repo's own packages."""
        parts = module.split("/")
        size = 2 if module.startswith("@") else 1
        folder = self._packages.get("/".join(parts[:size]))
        return None if folder is None else (folder, "/".join(parts[size:]))

    def _by_package(self, module):
        package = self._package(module)
        if package is None:
            return None
        folder, inside = package
        manifest = self._json(_inside(folder, "package.json"))
        return self._by_exports(folder, manifest.get("exports"), inside) or (
            self._first(_inside(folder, place + inside) for place in ("", "src/", "src/entrypoints/")) if inside
            else self._entry(folder, manifest))

    def _entry(self, folder, manifest):
        named = [manifest[field] for field in ("source", "types", "main") if isinstance(manifest.get(field), str)]
        return self._first(_inside(folder, path) for path in (*named, "src/index", "index", "src"))

    def _by_exports(self, folder, exports, inside):
        wanted = f"./{inside}" if inside else "."
        entries = exports if isinstance(exports, dict) and any(key.startswith(".") for key in exports) else {".": exports}
        return self._mapped(folder, *_match(entries, wanted))

    def _mapped(self, folder, value, middle):
        targets = [target.replace("*", middle).removeprefix("./") for target in _targets(value)]
        sources = [BUILD_FOLDERS.sub("src/", re.sub(r"\.d\.([cm]?)ts$", r".\1js", target)) for target in targets]
        return self._first(_inside(folder, target) for target in (*targets, *sources))

    def _by_private_name(self, folder, module):
        if not module.startswith("#"):
            return None
        for place in _ancestors(folder):
            manifest = self._json(_inside(place, "package.json"))
            if manifest:
                return self._mapped(place, *_match(_dict(manifest.get("imports")), module))
        return None

    # habits

    def _by_habit(self, folder, module):
        start = next((start for start in USUAL if module.startswith(start)), None)
        if start is None:
            return None
        package = next(place for place in _ancestors(folder) if not place or _inside(place, "package.json") in self._paths)
        return self._first(_inside(package, os.path.join(inside, module.removeprefix(start))) for inside in USUAL[start])
