"""Take a piece of code out of one project so that it can be written into another, without anybody typing it again."""
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import extract
import sharing
from imports import read_json

COMMENT = "comment"
IMPORTS = ("import_statement", "import_from_statement", "future_import_statement")
USES = {"identifier", "type_identifier", "shorthand_property_identifier"}
BINDS = {"identifier", "type_identifier", "shorthand_property_identifier_pattern"}
IN_PIECES = (".ts", ".mts", ".cts", ".tsx", ".js", ".jsx", ".mjs", ".py")  # of other languages the whole file comes
SCRIPTS = (".ts", ".mts", ".cts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte")
OWN_FILES = (".", "/", "~/", "@/", "#")
NODE = set("assert buffer child_process crypto dns events fs http https net os path process stream timers url util worker_threads zlib".split())
REQUIRED = re.compile(r"\brequire\(\s*['\"]([^'\"]+)['\"]\s*\)")
COMMON_WORDS = set("api app backend beauty bff client cms commerce core dev frontend lib mobile monorepo pdp plugin poc server shop shopify site starter store storefront strapi "
                   "test theme web website www".split())
SHORTEST_NAME = 3
LONG_NAME = 4  # shorter ones only count as a word of their own
BLOCKS = ("if_statement", "try_statement", "with_statement", "for_statement", "while_statement")
CHANGING = (*BLOCKS, "expression_statement", "for_in_statement", "switch_statement")
OWN_SCOPE = (*sharing.FUNCTIONS, "function_declaration", "class_declaration", "method_definition")
SHOWN = 80
PARSED = 64  # files that are kept as statements: a feature is looked at several times


class NotThere(LookupError):
    """The file has no such function."""


@dataclass(frozen=True)
class Piece:
    code: str
    imports: tuple  # (module, name) of everything the code imports, in the order of the file
    runs: tuple = ()  # what its file does when it is loaded and what stayed there


@dataclass(frozen=True)
class Statement:
    node: object
    text: str
    start: int
    end: int
    declares: frozenset
    uses: frozenset
    imports: tuple = ()  # (module, name, local name, text of the part)

    @property
    def is_import(self):
        return self.node.type in IMPORTS


def _walk(node, kinds):
    waiting = [node]
    while waiting:
        node = waiting.pop()
        if node.type in kinds:
            yield node
        waiting.extend(node.named_children)


def _names(node, kinds, src):
    return frozenset(extract.txt(found, src) for found in _walk(node, kinds))


def _made_inside(node, src):
    """The names that Python code gets from an `if` or `try` around imports, values and functions."""
    waiting, names = [node], set()
    while waiting:
        node = waiting.pop()
        if node.type in IMPORTS:
            names |= {local for _, _, local, _ in _imported(node, src)}
        elif node.type == "assignment":
            names |= _names(node.child_by_field_name("left"), BINDS, src)
        elif node.type in ("function_definition", "class_definition"):
            names.add(extract.txt(node.child_by_field_name("name"), src))
        else:
            waiting.extend(node.named_children)
    return frozenset(names)


def _declared(node, path, src):
    """The names that a statement at the top of a file brings into being."""
    if path.endswith(".py") and node.type in BLOCKS:
        return _made_inside(node, src)
    inner = node.child_by_field_name("declaration") or node.child_by_field_name("definition") or node
    if inner.type in ("lexical_declaration", "variable_declaration"):
        targets = [each.child_by_field_name("name") for each in inner.named_children if each.type == "variable_declarator"]
        return frozenset().union(*(_names(target, BINDS, src) for target in targets if target))
    if inner.type == "expression_statement" and path.endswith(".py"):
        targets = [each.child_by_field_name("left") for each in inner.named_children if each.type == "assignment"]
        return frozenset().union(*(_names(target, BINDS, src) for target in targets if target))
    name = inner.child_by_field_name("name")
    if name is not None and inner.type not in IMPORTS:
        return frozenset([extract.txt(name, src)])
    nameless = node.type == "export_statement" and node.child_by_field_name("source") is None and (inner is not node or any(
        child.type in sharing.FUNCTIONS for child in node.named_children))
    return frozenset([sharing.file_name(path)]) if nameless else frozenset()


def _imported(node, src):
    text = extract.txt(node, src)
    if node.type not in IMPORTS:
        return tuple((module, "*", "", "") for module in REQUIRED.findall(text))
    source = node.child_by_field_name("source") or node.child_by_field_name("module_name")
    module = extract.txt(source, src).strip("'\"`") if source else ""
    parts = []
    for part in _walk(node, ("import_clause", "namespace_import", "import_specifier", "dotted_name", "aliased_import", "wildcard_import")):
        whole = extract.txt(part, src)
        if part.type == "import_clause":
            parts += [(module, "default", extract.txt(child, src), extract.txt(child, src)) for child in part.named_children if child.type == "identifier"]
        elif part.type == "namespace_import":
            parts.append((module, "*", extract.txt(part.named_children[0], src), whole))
        elif part.type == "wildcard_import":
            parts.append((module, "*", "", whole))
        elif part.type in ("import_specifier", "aliased_import"):
            name, alias = part.child_by_field_name("name"), part.child_by_field_name("alias")
            parts.append((module or extract.txt(name, src), extract.txt(name, src) if module else "*", extract.txt(alias or name, src), whole))
        elif part != source and part.parent.type != "aliased_import":
            parts.append((module or whole, whole if module else "*", whole.split(".")[0], whole))
    return tuple(sorted(parts, key=lambda part: text.find(part[3]))) or ((module, "", "", ""),)


@lru_cache(PARSED)
def _parsed(path, src):
    """Every statement at the top of the file, with the comment that belongs to it."""
    found, children = [], [child for child in extract.parse(path, src).root_node.children if child.is_named]
    for place, node in enumerate(children):
        if node.type == COMMENT:
            continue
        start, first, end = node.start_byte, node, node.end_byte
        for above in reversed(children[:place]):
            on_a_line_of_its_own = above.prev_sibling is None or above.prev_sibling.end_point[0] < above.start_point[0]
            if above.type != COMMENT or first.start_point[0] - above.end_point[0] > 1 or not on_a_line_of_its_own:
                break
            start, first = above.start_byte, above
        after = children[place + 1] if place + 1 < len(children) else None
        if after is not None and after.type == COMMENT and after.start_point[0] == node.end_point[0]:
            end = after.end_byte
        found.append(Statement(node, src[start:end].decode("utf8", "replace"), start, end,
                               _declared(node, path, src), _names(node, USES, src), _imported(node, src)))
    return tuple(found)


def statements(path, code):
    """The statements at the top of a file, in order. `start` and `end` count bytes."""
    return _parsed(path, code.encode())


def is_script(path):
    return path.endswith(SCRIPTS)


def _list_parts(statement):
    """(name in the file, name outside) of `export { a, b as c }`."""
    listed = [child for child in statement.node.named_children if child.type == "export_clause"]
    found = []
    for part in listed[0].named_children if listed else ():
        if part.type == "export_specifier":
            name, alias = (part.child_by_field_name(field) for field in ("name", "alias"))
            found.append((name.text.decode(), (alias or name).text.decode()))
    return found


def _shares(statements, src):
    """{name outside: name in the file} of everything that the file exports and does not only pass on."""
    shared = {}
    for statement in statements:
        node = statement.node
        if node.type != "export_statement" or node.child_by_field_name("source") is not None:
            continue
        if any(child.type == "default" for child in node.children):
            name = next(iter(statement.declares), None) or next(
                (found for child in node.named_children if (found := sharing.wrapped_name(child, src))), None)
            shared.update({"default": name} if name else {})
        else:
            shared.update({outside: name for name, outside in _list_parts(statement)} or {name: name for name in statement.declares})
    return shared


@dataclass(frozen=True)
class Facts:
    shares: dict  # {name outside: name in the file}
    declares: frozenset
    imports: dict  # {name in the file: (module, name there)}
    passes_on: tuple  # (module, None for all of it or ((name there, name outside), ...))


def facts(path, text):
    """What a script exports, writes itself, imports and passes on."""
    src = text.encode()
    statements = _parsed(path, src)
    passes_on = tuple(
        (extract.txt(source, src).strip("'\"`"), tuple(_list_parts(statement)) if _export_list(statement) else None)
        for statement in statements if statement.node.type == "export_statement" and (source := statement.node.child_by_field_name("source")))
    imports = {local: (module, name) for statement in statements if statement.is_import for module, name, local, _ in statement.imports if local}
    return Facts(_shares(statements, src), frozenset().union(*(statement.declares for statement in statements)), imports, passes_on)


def _changes(node, src):
    """The names that get a value in a statement: `Tag` in `Tag.displayName = …`, `store` in `if (a) store = b`."""
    waiting, names = [node], set()
    while waiting:
        node = waiting.pop()
        if node.type == "assignment_expression":
            left = extract.txt(node.child_by_field_name("left"), src)
            names.add(re.split(r"[.\[]", left)[0].strip())
        waiting.extend(child for child in node.named_children if child.type not in OWN_SCOPE)
    return names


def _belongs(statement, known, wanted, src):
    """Whether a statement without a name of its own goes along: `Tag.displayName = …`, `export default Tag`, 'use client'."""
    node = statement.node
    if node.type == "export_statement":
        return not statement.declares and node.child_by_field_name("source") is None and bool(wanted & statement.uses)
    if node.type not in CHANGING or statement.declares:
        return False
    if node.named_children and node.named_children[0].type == "string":
        return statement.start == 0
    return bool(_changes(node, src) & known)


def _export_list(statement):
    return any(child.type == "export_clause" for child in statement.node.named_children)


def _needed(statements, wanted, src):
    """The places of all statements that the names in `wanted` cannot do without."""
    chosen, known, asked = set(), set(), set(wanted)
    made_here = frozenset().union(*(statement.declares for statement in statements))
    while asked:
        known |= asked & made_here
        new = {place for place, statement in enumerate(statements) if place not in chosen and not statement.is_import
               and (statement.declares & asked or _belongs(statement, known, wanted, src))}
        chosen |= new
        whole = [statements[place] for place in new if not _export_list(statements[place])]  # of a list only the wanted name stays
        asked = frozenset().union(*(statement.uses | statement.declares for statement in whole)) & made_here - known
    return chosen


def replaced(statement, node, text, last=None):
    """The text of a statement with something else in the place of one of its nodes, or of all from `node` to `last`."""
    code, start, end = statement.text.encode(), node.start_byte - statement.start, (last or node).end_byte - statement.start
    return (code[:start] + text.encode() + code[end:]).decode()


def _narrow(statement, used):
    """An import with only the names that are used, or None. One without names, `import './styles.css'`, is there for what it does."""
    kept = [part for part in statement.imports if part[2] in used or not part[2]]
    if not kept:
        return None
    clause = next((child for child in statement.node.named_children if child.type == "import_clause"), None)
    if len(kept) == len(statement.imports) or clause is None:
        return statement.text, kept
    alone = [part[3] for part in kept if part[1] == "default" or part[3].startswith("*")]
    named = [part[3] for part in kept if part[3] not in alone]
    return replaced(statement, clause, ", ".join([*alone, *(["{ " + ", ".join(named) + " }"] if named else [])])), kept


def _exported(statement, wanted):
    """`export { a, b }` with only the wanted names in it."""
    if not _export_list(statement):
        return statement.text
    listed = next(child for child in statement.node.named_children if child.type == "export_clause")
    parts = [part.text.decode() for part in listed.named_children
             if part.type == "export_specifier" and part.child_by_field_name("name").text.decode() in wanted]
    return ("export type { " if is_type_only(statement.node) else "export { ") + ", ".join(parts) + " }"


def is_type_only(node):
    """`import type { A } from …` and `export type { A }`."""
    return any(child.type == "type" for child in node.children)


def _left_behind(statements, chosen):
    """What the file does when it is loaded, as far as it does not come along: `register(x)`."""
    calls = (statement for place, statement in enumerate(statements) if place not in chosen and statement.node.type in CHANGING and not statement.declares)
    return tuple(" ".join(statement.node.text.decode("utf8", "replace").split())[:SHOWN] for statement in calls)


def _local(statements, name, src):
    """What a name is called inside the file, or None when the file does not write it."""
    declared = frozenset().union(*(statement.declares for statement in statements))
    outside = _shares(statements, src).get(name)
    return next((one for one in (name, outside, name.split(".")[0]) if one in declared), None)


def cut(path, text, names=None):
    """`names` out of the file `text`, with the constants, types, helpers and imports they need. Without names: the whole file."""
    src = text.encode()
    if not path.endswith(IN_PIECES):
        return Piece(text, ())
    statements = _parsed(path, src)
    if names is None:
        return Piece(text, tuple((module, one) for statement in statements for module, one, _, _ in statement.imports))
    asked = {name: _local(statements, name, src) for name in ([names] if isinstance(names, str) else names)}
    if None in asked.values():
        raise NotThere(f"nothing called {next(name for name, local in asked.items() if local is None)!r} in {path}")
    wanted = frozenset(asked.values())
    chosen = _needed(statements, wanted, src)
    used = frozenset().union(*(statements[place].uses for place in chosen))
    out, imports, last = [], [], None
    for place, statement in enumerate(statements):
        if statement.is_import:
            narrowed = _narrow(statement, used)
            if narrowed is None:
                continue
            code, parts = narrowed
        elif place in chosen:
            code, parts = _exported(statement, wanted) if statement.node.type == "export_statement" else statement.text, statement.imports
        else:
            continue
        if last is not None:
            between = src[statements[last].end : statement.start].decode("utf8", "replace")
            neighbours = last == place - 1 and not between.strip()
            both_imports = statement.is_import and statements[last].is_import
            out.append(between if neighbours else "\n" if both_imports else "\n\n")
        out.append(code)
        imports += [(module, one) for module, one, _, _ in parts]
        last = place
    return Piece("".join(out) + "\n", tuple(imports), _left_behind(statements, chosen))


def is_own_file(module):
    """Whether an import means a file of the project itself, as far as the text can tell."""
    return module.startswith(OWN_FILES)


def changed(codes, changes):
    """The codes after every {old, new}. An `old` that is in none of them is an error: the agent expected something else."""
    for change in changes:
        if not change["old"]:
            raise ValueError("an empty text cannot be changed")
        if not any(change["old"] in code for code in codes):
            raise ValueError(f"not in the code: {change['old']!r}. Nothing was written")
        codes = [code.replace(change["old"], change["new"]) for code in codes]
    return codes


def name_of(project):
    """A pattern for the name of a project or of its client, or None when it has only common words in it."""
    words = {word for word in (project, *re.split(r"[-_./]", project)) if len(word) >= SHORTEST_NAME and word.lower() not in COMMON_WORDS}
    names = [f"(?i:{re.escape(word)})" if len(word) >= LONG_NAME else _as_a_word(re.escape(word)) for word in sorted(words)]
    return re.compile("|".join(names)) if names else None


def _as_a_word(short):
    """`gmg` in `gmg-card`, `gmgTheme` and `useGmg`, not in `segmgent`."""
    return rf"(?<![A-Za-z])(?i:{short})(?![a-z])|(?<=[a-z])(?:{short.capitalize()}|{short.upper()})(?![a-z])"


def mentions(code, project):
    """The lines that name the project the code comes from. One client's name must not end up in another client's code."""
    pattern = name_of(project)
    return [number for number, line in enumerate(code.split("\n"), 1) if pattern and pattern.search(line)]


def inside(root, to):
    """A path as it is written from the top of the project. One that leads out of it is an error."""
    base = Path(root).resolve()
    target = (base / to).resolve()
    if not to or target == base or base not in target.parents or ".git" in map(str.lower, target.relative_to(base).parts):
        raise ValueError(f"{to!r} is not a file inside this project")
    return target.relative_to(base).as_posix()


def _create(targets):
    made = []
    try:
        for target, code in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "x", encoding="utf8") as handle:
                made.append(target)
                handle.write(code)
    except OSError as problem:
        for target in made:
            target.unlink()
        raise ValueError(f"{problem}. Nothing was written") from problem


def write(root, files):
    """Create new files, (path, code) pairs, inside the project: all of them or none. Never replaces a file."""
    targets = [(Path(root).resolve() / inside(root, to), code) for to, code in files]
    if len({str(target).lower() for target, _ in targets}) < len(targets):
        raise ValueError("two files would get the same place. Nothing was written")
    there = next((to for (to, _), (target, _) in zip(files, targets, strict=True) if target.exists()), None)
    if there:
        raise ValueError(f"{there} is there already. Give a new file, or read the code with show_existing and edit the file yourself")
    _create(targets)


def _package(module):
    return "/".join(module.split("/")[: 2 if module.startswith("@") else 1])


def missing_packages(target, root, modules):
    """Packages the code imports that no package.json around `target` names."""
    target, root = Path(target), Path(root)
    if target.suffix not in SCRIPTS:
        return []
    known = set()
    for folder in [folder for folder in target.parents if folder == root or root in folder.parents]:
        manifest = folder / "package.json"
        if manifest.exists():
            content = read_json(manifest.read_text(encoding="utf8", errors="replace"))
            known |= {name for part, names in content.items() if part.lower().endswith("dependencies") and isinstance(names, dict) for name in names}
    wanted = {_package(module) for module in modules if module and not is_own_file(module) and not module.startswith("node:")}
    return sorted(wanted - known - NODE)
