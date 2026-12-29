"""The name of a function or type, wherever its language keeps it."""

import re

from parse.nodes import text_of

NAME = re.compile(r"[\w$][\w$.-]*[?!=]?")  # anything else is an operator, or a macro the parser took for a name
TERRAFORM_BLOCKS = ("resource", "module", "data")


def name_of(node, source):
    if node.type == "block":
        return _terraform_name(node, source)
    if node.type == "impl_item":
        return text_of(node.child_by_field_name("type"), source).split("<")[0]
    named = _named(node)
    if named is None:
        return None
    plain = re.sub(r"<.*", "", text_of(named, source), flags=re.S).strip().split("::")[-1]
    return plain if NAME.fullmatch(plain) else None


def _named(node):
    """The node that holds the name."""
    named = node.child_by_field_name("name")
    if named is None:
        named = next((child for child in node.named_children if child.type == "object_reference"), None)
    if named is not None:
        return named
    named = _declarator(node)  # C keeps the name inside the declarator: `char *name(int x)`
    while named is not None and _declarator(named) is not None:
        named = _declarator(named)
    return named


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
