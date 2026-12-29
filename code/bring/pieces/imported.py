"""What an import statement of a script or a Python file brings in."""

import re

from bring.pieces.kinds import IMPORTS
from bring.pieces.walk import walk
from parse.nodes import text_of

REQUIRED = re.compile(r"\brequire\(\s*['\"]([^'\"]+)['\"]\s*\)")


LISTED = ("import_specifier", "aliased_import")
PARTS = ("import_clause", "namespace_import", "dotted_name", "wildcard_import", *LISTED)


def imported(node, src):
    """(module, name there, name here, text of the part) of everything a statement imports."""
    text = text_of(node, src)
    if node.type not in IMPORTS:
        return tuple((module, "*", "", "") for module in REQUIRED.findall(text))
    source = node.child_by_field_name("source") or node.child_by_field_name("module_name")
    module = text_of(source, src).strip("'\"`") if source else ""
    parts = [names for part in walk(node, PARTS) if part != source for names in _names(part, module, src)]
    return tuple(sorted(parts, key=lambda part: text.find(part[3]))) or ((module, "", "", ""),)


def _names(part, module, src):
    whole = text_of(part, src)
    if part.type == "import_clause":
        defaults = [text_of(child, src) for child in part.named_children if child.type == "identifier"]
        return [(module, "default", name, name) for name in defaults]
    if part.type == "namespace_import":
        return [(module, "*", text_of(part.named_children[0], src), whole)]
    if part.type == "wildcard_import":
        return [(module, "*", "", whole)]
    if part.type in LISTED:
        name, alias = part.child_by_field_name("name"), part.child_by_field_name("alias")
        there, here = text_of(name, src), text_of(alias or name, src)
        return [(module, there, here, whole) if module else (there, "*", here, whole)]
    if part.parent.type == "aliased_import":
        return []  # it was read with the alias
    return [(module, whole, whole, whole) if module else (whole, "*", whole.split(".")[0], whole)]
