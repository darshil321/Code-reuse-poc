"""Functions and types of the languages that need no import resolution. One table entry per language.

TypeScript, JavaScript, Go, Python and Java are read by extract.py, which also follows their imports.
"""
import hashlib
import importlib
import json
import re
from collections import namedtuple
from functools import lru_cache

import tree_sitter as T

# functions, types: node types that define one. calls: query whose @f is what gets called.
Language = namedtuple("Language", "package grammar endings functions types calls private", defaults=("", None))

C_CALLS = "(call_expression function: (_) @f)"
C_TYPES = ("struct_specifier", "class_specifier", "enum_specifier")
LANGUAGES = {
    "kotlin": Language(
        "tree_sitter_kotlin", "language", (".kt", ".kts"), ("function_declaration",),
        ("class_declaration", "object_declaration", "companion_object"), "(call_expression . (_) @f)", r"\b(private|protected|internal)\b"),
    "swift": Language(
        "tree_sitter_swift", "language", (".swift",), ("function_declaration", "protocol_function_declaration"),
        ("class_declaration", "protocol_declaration"), "(call_expression . (_) @f)", r"\b(private|fileprivate)\b"),
    "dart": Language(
        "tree_sitter_dart", "language", (".dart",), ("function_signature",),
        ("class_definition", "mixin_declaration", "extension_declaration", "enum_declaration"), "", r"\b_\w+\s*\("),
    "php": Language(
        "tree_sitter_php", "language_php", (".php",), ("function_definition", "method_declaration"),
        ("class_declaration", "interface_declaration", "trait_declaration", "enum_declaration"),
        "(function_call_expression function: (_) @f) (member_call_expression name: (_) @f) (scoped_call_expression name: (_) @f)",
        r"\b(private|protected)\b"),
    "ruby": Language(
        "tree_sitter_ruby", "language", (".rb", ".rake"), ("method", "singleton_method"), ("class", "module"),
        "(call method: (_) @f)"),
    "rust": Language(
        "tree_sitter_rust", "language", (".rs",), ("function_item", "function_signature_item"),
        ("struct_item", "enum_item", "trait_item", "impl_item"), C_CALLS, r"^(?!.*\bpub\b)"),
    "csharp": Language(
        "tree_sitter_c_sharp", "language", (".cs",), ("method_declaration", "local_function_statement"),
        ("class_declaration", "interface_declaration", "struct_declaration", "record_declaration", "enum_declaration"),
        "(invocation_expression function: (_) @f)", r"^(?!.*\b(public|internal)\b)"),
    "c": Language("tree_sitter_c", "language", (".c",), ("function_definition",), C_TYPES, C_CALLS, r"^\s*static\b"),
    "cpp": Language(
        "tree_sitter_cpp", "language", (".cc", ".cpp", ".cxx", ".hpp", ".hh", ".h"), ("function_definition",), C_TYPES, C_CALLS,
        r"^\s*static\b"),
    "shell": Language("tree_sitter_bash", "language", (".sh", ".bash", ".zsh"), ("function_definition",), (), "(command_name (word) @f)"),
    "terraform": Language("tree_sitter_hcl", "language", (".tf", ".hcl"), (), ("block",)),
    "sql": Language(
        "tree_sitter_sql", "language", (".sql",), ("create_function", "create_procedure"),
        ("create_view", "create_materialized_view", "create_table"), "(invocation (object_reference) @f)"),
}
ENDINGS = {ending: name for name, language in LANGUAGES.items() for ending in language.endings}
TERRAFORM_BLOCKS = ("resource", "module", "data")
COMMENTS = ("comment", "line_comment", "block_comment", "documentation_comment", "multiline_comment")
BETWEEN_COMMENT_AND_CODE = ("attribute_item", "annotation", "attribute_list", "modifiers")
CONTAINERS_ONLY = ("impl_item", "companion_object")  # their functions count, they themselves are no type of their own
MAX_SIGNATURE, MAX_DOC, MAX_CALL = 400, 1200, 90
SCRIPT = re.compile(rb"<script\b[^>]*>(.*?)</script\s*>", re.S | re.I)
NAME = re.compile(r"[\w$][\w$.-]*[?!=]?")  # anything else is an operator, or a macro the parser took for a name
NOTEBOOK_COMMAND = re.compile(r"^\s*[%!?].*$", re.M)


@lru_cache(maxsize=None)
def parser(name):
    return T.Parser(grammar(name))


@lru_cache(maxsize=None)
def grammar(name):
    language = LANGUAGES[name]
    return T.Language(getattr(importlib.import_module(language.package), language.grammar)())


def text_of(node, source):
    return source[node.start_byte : node.end_byte].decode("utf8", "replace")


def clean_doc(comment):
    comment = re.sub(r"\A#!.*\n?", "", comment)  # the interpreter line of a script
    bare = re.sub(r"^\s*(/\*\*?|\*/|\*|//[/!]?|#+|--+)\s?", "", comment, flags=re.M)
    bare = re.sub(r"\*/\s*$|</?\w+>", "", bare)
    return re.sub(r"[ \t]+", " ", bare).strip()[:MAX_DOC]


def doc_above(node, source):
    """The comment that ends right above `node`, attributes and annotations in between allowed."""
    while node.prev_sibling is None and node.parent is not None and node.parent.start_byte == node.start_byte:
        node = node.parent  # the comment stands in front of a wrapper, such as an SQL statement
    found, before, line = [], node.prev_sibling, node.start_point[0]
    while before is not None and line - _last_line(before) <= 1:
        if before.type in COMMENTS:
            found.append(text_of(before, source).rstrip("\n"))
        elif before.type not in BETWEEN_COMMENT_AND_CODE:
            break
        line, before = before.start_point[0], before.prev_sibling
    return clean_doc("\n".join(reversed(found)))


def _last_line(node):
    """A Rust doc comment includes its line break, so it ends at column 0 of the next line."""
    line, column = node.end_point
    return line - 1 if column == 0 and line > node.start_point[0] else line


def name_of(node, source):
    if node.type == "block":
        return _terraform_name(node, source)
    if node.type == "impl_item":
        return text_of(node.child_by_field_name("type"), source).split("<")[0]
    named = node.child_by_field_name("name")
    if named is None:
        named = next((child for child in node.named_children if child.type == "object_reference"), None)
    if named is None:  # C keeps the name inside the declarator: `char *name(int x)`
        named = _declarator(node)
        while named is not None and _declarator(named) is not None:
            named = _declarator(named)
    if named is None:
        return None
    plain = re.sub(r"<.*", "", text_of(named, source), flags=re.S).strip().split("::")[-1]
    return plain if NAME.fullmatch(plain) else None


def _declarator(node):
    """What `*x`, `&x` or `x(int)` is wrapped around."""
    if node.type == "reference_declarator":
        return node.named_children[-1] if node.named_children else None
    return node.child_by_field_name("declarator")


def _terraform_name(node, source):
    first, *labels = [child for child in node.named_children if child.type in ("identifier", "string_lit")] or [None]
    if first is None or text_of(first, source) not in TERRAFORM_BLOCKS or not labels:
        return None
    return ".".join(text_of(label, source).strip('"') for label in labels)


def _body(node):
    kinds = ("function_body", "class_body", "enum_class_body", "body", "field_declaration_list")
    return node.child_by_field_name("body") or next((child for child in node.named_children if child.type in kinds), None)


def _signature(node, source):
    body = _body(node)
    end = body.start_byte if body is not None else min(node.end_byte, node.start_byte + MAX_SIGNATURE)
    return re.sub(r"\s+", " ", source[node.start_byte : end].decode("utf8", "replace")).strip(" {:=")[:MAX_SIGNATURE]


def _whole(node):
    """Dart keeps signature and body side by side; everywhere else the node is the whole function."""
    if node.type != "function_signature":
        return node, node
    outer = node.parent if node.parent.type == "method_signature" else node
    after = outer.next_named_sibling
    return outer, after if after is not None and after.type == "function_body" else outer


def _symbol(node, source, name, kind, parent, private):
    first, last = _whole(node)
    code = source[first.start_byte : last.end_byte].decode("utf8", "replace")
    signature = _signature(first, source)
    return {
        "name": name, "kind": kind, "parent": parent, "sig": signature, "doc": doc_above(first, source),
        "exported": not (private and re.search(private, signature)), "line": first.start_point[0] + 1, "end": last.end_point[0] + 1,
        "hash": hashlib.sha1(re.sub(r"\s+", "", code).encode()).hexdigest()[:16], "b0": first.start_byte, "b1": last.end_byte,
    }


def symbols(name, root, source):
    language, found = LANGUAGES[name], []
    pending = [(root, None)]
    while pending:
        node, parent = pending.pop()
        inside = parent
        if node.type in language.functions or node.type in language.types:
            called = name_of(node, source)
            is_type = node.type in language.types
            # `struct user *x;` only mentions a type
            if called and not (node.type in C_TYPES and node.child_by_field_name("body") is None):
                if node.type not in CONTAINERS_ONLY:
                    kind = "class" if is_type else "method" if parent else "function"
                    found.append(_symbol(node, source, called, kind, parent, language.private))
                inside = called if is_type else parent
        pending.extend((child, inside) for child in reversed(node.named_children))
    return found


def calls(name, root, source):
    if not LANGUAGES[name].calls:
        return []
    found = []
    for _, captured in T.QueryCursor(T.Query(grammar(name), LANGUAGES[name].calls)).matches(root):
        for node in captured.get("f", ()):
            called = re.sub(r"\s+", "", text_of(node, source))[-MAX_CALL:]
            if re.search(r"[\w$?!]$", called):
                found.append((called, node.start_point[0] + 1, node.start_byte))
    return found


def readable(path, source):
    """The code in a file that holds more than code. Line numbers count from here, so every reader must use this."""
    if path.endswith(".ipynb"):
        return _notebook(source)
    if path.endswith((".vue", ".svelte")):
        return _scripts_only(source)
    return source


def _notebook(source):
    """The code cells of a notebook, one after the other, without its shell and magic commands."""
    try:
        cells = json.loads(source).get("cells", [])
        code = ["".join(cell["source"]) for cell in cells if cell.get("cell_type") == "code"]
    except (ValueError, AttributeError, KeyError, TypeError):
        return b""
    return "\n\n".join(NOTEBOOK_COMMAND.sub("", cell) for cell in code).encode()


def _scripts_only(source):
    """Everything outside <script> becomes blank, so the lines keep their numbers."""
    out, end = [], 0
    for script in SCRIPT.finditer(source):
        out += [_blank(source[end : script.start(1)]), script.group(1)]
        end = script.end(1)
    return b"".join([*out, _blank(source[end:])])


def _blank(text):
    return re.sub(rb"[^\n]", b" ", text)
