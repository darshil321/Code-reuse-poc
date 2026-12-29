"""A feature out of another project: a piece of code with everything it needs from the other files there, put together again here.

Only for scripts (TypeScript, JavaScript, Vue, Svelte): there the text of an import says which file it means.
"""
import os
import re
import threading
from dataclasses import dataclass, field

import bring
import extract
import languages
from imports import Modules, main_package, read_json

MOST_FILES, MOST_LINES = 15, 2000
ALL = ("*", "")  # `import * as a` and `import './a'` need the whole file
SAMPLE = 12  # files that show how this project writes its imports
RELATIVE = re.compile(r"\bfrom\s*['\"]\.{1,2}/[^'\"]*?(\.js)?['\"]")
STAND_IN = r"(?:mock|doMock|unmock|importActual|requireActual|importOriginal)(?:<[^()]*>)?\(\s*"
ELSEWHERE = re.compile(rf"(\bfrom\s*|\bimport\s*\(\s*|\brequire\(\s*|\b{STAND_IN})(['\"])([^'\"\n]+)\2")
TEMPLATES = (".vue", ".svelte")  # the code is only a part of these files
WHOLE = ("string", "template_string", "regex", "jsx_text")  # nothing in these is a comment or a mere line break
WITHOUT_ENDING = (".d.ts", ".tsx", ".ts", ".jsx", ".js")


class Files:
    """The files of one project, and which of them an import means. Several threads may ask."""

    def __init__(self, paths, raw):
        """raw: from a path to the text of the file."""
        self.paths, self.raw, self._lock, text = frozenset(paths), raw, threading.RLock(), self.text
        code = {path for path in self.paths if extract.lang_of(path) in ("ts", "tsx") or path.endswith(TEMPLATES)}
        folders = {}
        for path in sorted(self.paths):
            if os.path.basename(path) == "package.json" and isinstance(name := read_json(text(path)).get("name"), str):
                folders.setdefault(name, []).append(os.path.dirname(path))
        packages = {name: folder for name, places in folders.items() if (folder := main_package(places)) is not None}
        self.code, self._modules, self._facts = code, Modules(code, self.paths, text, packages), {}

    def text(self, path):
        """The code in a file. Outside of the scripts of a Vue or Svelte file there are blanks, as many as the bytes that stood there."""
        raw = self.raw(path)
        return languages.readable(path, raw.encode()).decode() if path.endswith(TEMPLATES) else raw

    def resolve(self, file, module):
        with self._lock:
            return self._modules.resolve(file, module)

    def shortcut(self, file, path):
        with self._lock:
            return self._modules.shortcut(file, path)

    def facts(self, path):
        with self._lock:
            if path not in self._facts:
                self._facts[path] = bring.facts(path, self.text(path))
            return self._facts[path]

    def origin(self, path, name, seen=()):
        """(file, name) of where `name`, imported from the file `path`, is written. Name None: the file as a whole is needed."""
        if name in ALL or (path, name) in seen:
            return path, None
        facts, seen = self.facts(path), (*seen, (path, name))
        local = facts.shares.get(name, name)
        if local in facts.declares:
            return path, name
        passed = [(module, there) for module, names in facts.passes_on for there, outside in names or () if outside == name]
        for module, there in [*([facts.imports[local]] if local in facts.imports else []), *passed]:
            if target := self.resolve(path, module):
                return self.origin(target, there, seen)
        for module, names in facts.passes_on:
            target = self.resolve(path, module) if names is None else None
            found = self.origin(target, name, seen) if target else (None, None)
            if found[1]:
                return found
        return path, None


@dataclass(frozen=True)
class Part:
    path: str  # in its own project
    to: str
    names: tuple  # nothing: the whole file
    code: str
    original: str  # with the imports it had there


@dataclass(frozen=True)
class Result:
    parts: tuple  # the asked piece first
    modules: tuple  # packages that the code imports
    used_here: dict = field(default_factory=dict)  # {name: file here} of what this project has word for word
    differs: dict = field(default_factory=dict)  # {name: file here} of what is called the same here and is something else
    left: tuple = ()  # (name, module) of what did not come
    runs: tuple = ()  # what the file of the asked piece does when it is loaded, which did not come


def _tokens(path, code):
    """The words and signs of some code without its imports. Comments, line breaks, kinds of quotes and trailing commas do not count."""
    waiting, found = [statement.node for statement in reversed(bring.statements(path, code)) if not statement.is_import], []
    while waiting:
        node = waiting.pop()
        if node.type == "comment":
            continue
        if node.children and node.type not in WHOLE:
            if node.type.endswith("_statement") and node.type != "export_statement":
                found.append(node.type)  # after a bare `return` the next line is a statement of its own
            waiting.extend(reversed(node.children))
            continue
        text = node.text.decode("utf8", "replace")
        if text in (")", "]", "}") and found and found[-1] == ",":
            found.pop()
        found.append(f"'{text[1:-1]}'" if node.type == "string" else " ".join(text.split()) if node.type == "jsx_text" else text)
    return [token for token in found if token not in (";", "export", "default")]


def _imports_of(path, piece):
    """{name in the file: (module, name there)}; an import without names stands under its module."""
    return {local or module: (module, name) for statement in bring.statements(path, piece.code) for module, name, local, _ in statement.imports}


def same(there, here, asked, seen=()):
    """Whether two functions do the same. asked: ((file, name) there, (file, name) here). What they import has to be the same too."""
    if asked in seen:
        return True
    (path, name), (place, local) = asked
    if name is None or local is None:
        return False
    try:
        pieces = bring.cut(path, there.text(path), [name]), bring.cut(place, here.text(place), [local])
    except bring.NotThere:
        return False
    imports = _imports_of(path, pieces[0]), _imports_of(place, pieces[1])
    return imports[0].keys() == imports[1].keys() and _tokens(path, pieces[0].code) == _tokens(place, pieces[1].code) and all(
        _same_import(there, here, (path, *imports[0][one]), (place, *imports[1][one]), (*seen, asked)) for one in imports[0])


def _same_import(there, here, mine, yours, seen):
    files = there.resolve(mine[0], mine[1]), here.resolve(yours[0], yours[1])
    if files == (None, None):
        return mine[1:] == yours[1:] and not bring.is_own_file(mine[1])
    return None not in files and same(there, here, (there.origin(files[0], mine[2]), here.origin(files[1], yours[2])), seen)


def bare(path):
    """A path without the ending that an import leaves out."""
    ending = next((ending for ending in WITHOUT_ENDING if path.endswith(ending)), "")
    return path.removesuffix(ending) if ending else path


class Feature:
    def __init__(self, there, here, exported):
        """there, here: the Files of both projects. exported: from a name to the files here that export it."""
        self._there, self._here, self._exported = there, here, exported

    def bring(self, path, names, to, leave=(), tests=None, near=None, different=()):
        """names None: the whole file. leave: texts with imports that somebody else takes care of. tests: (file there, file here).

        near: the files that lie where the new ones go. One of them is taken for a file that came along earlier, unless it is
        in `different`.
        """
        self._leave, self._chosen, self._left, self._used, self._differs = leave, {}, {}, {}, {}
        origins = [self._there.origin(path, name) for name in names or ()]
        path = origins[0][0] if origins else path  # a barrel file only passes it on
        self._wanted = {path: frozenset(name for _, name in origins) if origins and all(name for _, name in origins) else None}
        self._pieces, self._places = {}, {path: to}
        if tests:
            self._wanted[tests[0]], self._places[tests[0]] = None, tests[1]
        self._gather()
        self._set_places(os.path.dirname(to), frozenset(near or ()), different)
        self._ending = self._usual_ending(to)
        parts = tuple(Part(file, self._places[file], tuple(sorted(self._wanted[file] or ())), self._joined(file), self._there.raw(file) if file.endswith(TEMPLATES) else piece.code)
                      for file, piece in self._pieces.items())
        modules = dict.fromkeys(module for file, piece in self._pieces.items() for module, _ in piece.imports
                                if not self._there.resolve(file, module) and not bring.is_own_file(module))
        return Result(parts, tuple(modules), dict(self._used), dict(self._differs), tuple(self._left), self._pieces[path].runs)

    # which files

    def _gather(self):
        waiting = list(self._wanted)
        while waiting:
            file = waiting.pop(0)
            names = self._wanted[file]
            piece = self._pieces[file] = bring.cut(file, self._there.text(file), names)
            for target, name in self._needs(file, piece):
                before = self._wanted.get(target, frozenset())
                after = None if name is None or before is None else before | {name}
                if after != before or target not in self._wanted:
                    self._wanted[target] = after
                    waiting += [target] if target not in waiting else []

    def _needs(self, file, piece):
        """(file, name) of what a piece takes from other files and that has to come along."""
        for statement in bring.statements(file, piece.code):
            if statement.is_import:
                for module, name, _, _ in statement.imports:
                    found = self._source(file, module, name)
                    if found and found[0] == "there":
                        yield found[1:]
            else:
                for before, _, module in ELSEWHERE.findall(statement.text):
                    target = self._whole(file, module)
                    if target and not (re.match(STAND_IN, before) and (target in self._wanted or target in self._used_files())):
                        yield target, None

    def _whole(self, file, module):
        """The file that `import('…')`, `export * from '…'` or `mock('…')` means, when it comes along."""
        target = None if self._is_left(module) else self._there.resolve(file, module)
        if target is None or target in self._wanted or self._fits(module.split("/")[-1], module):
            return target
        return None

    def _is_left(self, module):
        return any(re.search(rf"(?<![\w./@~-]){re.escape(module)}(?![\w./-])", text) for text in self._leave)

    def _source(self, file, module, name):
        """Where an imported name comes from: ("there", file, name), ("here", file, name), or None when its import stays."""
        target = self._there.resolve(file, module)
        if target is None or self._is_left(module):
            if target is None and bring.is_own_file(module):
                self._left[(name or module, module)] = True
            return None
        origin = self._there.origin(target, name)
        if origin not in self._chosen:
            self._chosen[origin] = self._choose(*origin, name, module)
        if self._chosen[origin] is None:
            self._left[(name or module, module)] = True
        return self._chosen[origin]

    def _choose(self, target, name, asked, module):
        local = name and self._there.facts(target).shares.get(name, name)
        if target not in self._places and local:
            for place in self._exported(local):
                if same(self._there, self._here, ((target, name), (place, self._shared_as(place, local)))):
                    self._used[local] = place
                    return "here", place, self._shared_as(place, local)
                self._differs.setdefault(local, place)
        if target in self._wanted or self._fits(asked if asked not in (*ALL, "default") else module, module):
            return "there", target, name
        return None

    def _fits(self, name, module):
        """Whether one more file may come along. What does not fit is reported."""
        lines = sum(piece.code.count("\n") for piece in self._pieces.values())
        if len(self._wanted) < MOST_FILES and lines < MOST_LINES:
            return True
        self._left[(name, module)] = True
        return False

    def _shared_as(self, place, local):
        """Under which name a file here exports what it calls `local`."""
        shares = self._here.facts(place).shares
        return local if shares.get(local) == local else next((outside for outside, name in shares.items() if name == local), local)

    def _used_files(self):
        """{file there: file here} of what is taken from this project."""
        return {target: found[1] for (target, _), found in self._chosen.items() if found and found[0] == "here"}

    # where they go

    def _set_places(self, folder, near, different):
        maybe_the_same = {path for path in near if path not in different and path not in self._places.values()}
        taken = {bare(path).lower() for path in (*self._here.paths, *near, *self._places.values()) if path not in maybe_the_same}
        for file in self._pieces:
            if file in self._places:
                continue
            stem, ending = os.path.splitext(os.path.basename(file))
            above = os.path.basename(os.path.dirname(file)) or "own"
            stems = [above] if stem == "index" else [stem, f"{above}-{stem}"]
            free = (os.path.join(folder, one) for one in (*stems, *(f"{stems[0]}-{number}" for number in range(2, 100))))
            others = {bare(path).lower() for path in maybe_the_same if not path.endswith(ending)}
            place = next(one for one in free if one.lower() not in taken | others)
            taken.add(place.lower())
            self._places[file] = place + ending

    def _usual_ending(self, to):
        """'.js' when the files around `to` write it in their relative imports."""
        near = sorted((path for path in self._here.code if path.endswith((".ts", ".tsx"))), key=lambda path: (-len(os.path.commonprefix([path, to])), path))
        found = [match for path in near[:SAMPLE] for match in RELATIVE.findall(self._here.text(path))]
        return ".js" if found and sum(map(bool, found)) * 2 > len(found) else ""

    # what they say

    def _module(self, place, target):
        """How the new file `place` imports the file `target`."""
        if target in self._here.paths and not target.startswith(os.path.dirname(place) + "/"):
            if shortcut := self._here.shortcut(place, target):
                return shortcut
        path = os.path.relpath(target, os.path.dirname(place) or ".")
        short = bare(path)
        if short != path:
            path = short + self._ending if self._ending else short.removesuffix("/index")
        return path if path.startswith(".") else f"./{path}"

    def _joined(self, file):
        code, place, out, last = self._pieces[file].code.encode(), self._places[file], [], 0
        found = bring.statements(file, code.decode())
        if file.endswith(TEMPLATES):  # the same bytes stand at the same places in both
            code = self._there.raw(file).encode()
        for statement in found:
            text = self._new_import(file, place, statement) if statement.is_import else ELSEWHERE.sub(
                lambda match: self._new_text(file, place, match), statement.text)
            out += [code[last : statement.start], text.encode()]
            last = statement.end
        return b"".join([*out, code[last:]]).decode()

    def _new_text(self, file, place, match):
        before, quote, module = match.groups()
        target = None if self._is_left(module) else self._there.resolve(file, module)
        path = self._places.get(target) or self._used_files().get(target)
        return f"{before}{quote}{self._module(place, path) if path else module}{quote}"

    def _new_import(self, file, place, statement):
        """The import with its new path. Names that now come from different files get an import each."""
        lines = {}
        for module, name, local, text in statement.imports:
            found = self._source(file, module, name)
            if not found:
                lines.setdefault(module, []).append((name, name, local, text))
                continue
            path = self._places[found[1]] if found[0] == "there" else found[1]
            lines.setdefault(self._module(place, path), []).append((name, found[2] or name, local, text))
        source = statement.node.child_by_field_name("source")
        if len(lines) == 1 and all(before == after for parts in lines.values() for before, after, _, _ in parts):
            quote = source.text[:1].decode()
            return bring.replaced(statement, source, f"{quote}{next(iter(lines))}{quote}")
        head = "import type" if bring.is_type_only(statement.node) else "import"
        end = ";\n" if any(child.type == ";" for child in statement.node.children) else "\n"
        imports = end.join(f"{head} {_clause(parts)} from '{module}'" for module, parts in lines.items())
        return bring.replaced(statement, statement.node, imports, source)


def _clause(parts):
    """`Default, * as all, { type A, b as c }`"""
    alone = [local for _, name, local, _ in parts if name == "default"][:1]
    alone += [f"* as {local}" for _, name, local, _ in parts if name == "*"]
    named = [("type " if text.startswith("type ") else "") + (name if name == local else f"{name} as {local}")
             for _, name, local, text in parts if name != "*" and (name != "default" or local not in alone)]
    return ", ".join([*alone, *(["{ " + ", ".join(named) + " }"] if named else [])])
