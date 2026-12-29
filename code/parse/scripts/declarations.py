"""Functions and values that a script declares."""

from parse.nodes import MAX_SIGNATURE
from parse.scripts.classes import read_class
from parse.scripts.names import FUNCTIONS, declared_name
from parse.scripts.require import required


def read_declaration(node, span, exported, doc, found):
    """span: the declaration with `export` in front, if there is one. Anything else than a declaration is left alone."""
    if node.type in DECLARATIONS:
        DECLARATIONS[node.type](node, span, exported, doc, found)


def _function(node, span, exported, doc, found):
    found.add(declared_name(node, found), "function", node, span, doc, exported)


def _variables(node, span, exported, doc, found):
    for declarator in node.named_children:
        if declarator.type == "variable_declarator":
            _variable(declarator, span, exported, doc, found)


def _variable(declarator, span, exported, doc, found):
    old_imports = required(declarator, found.source)
    if old_imports is not None:
        found.imports.extend(old_imports)
        return
    name, value = declarator.child_by_field_name("name"), declarator.child_by_field_name("value")
    kind = _kind(value)
    if name is None or name.type != "identifier" or (kind == "const" and not exported):
        return
    called = found.text(name)
    found.add(called, kind, value if kind == "function" else declarator, span, doc, exported)
    if kind == "function":
        found.symbols[-1]["sig"] = f"{called} = {found.symbols[-1]['sig']}"[:MAX_SIGNATURE]


def _kind(value):
    if value is not None and value.type in FUNCTIONS:
        return "function"
    return "value_fn" if value is not None and value.type == "call_expression" else "const"


DECLARATIONS = {
    **dict.fromkeys(("function_declaration", "generator_function_declaration", "function_signature"), _function),
    **dict.fromkeys(("lexical_declaration", "variable_declaration"), _variables),
    **dict.fromkeys(("class_declaration", "abstract_class_declaration"), read_class),
}
