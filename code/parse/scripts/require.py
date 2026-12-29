"""`require()`, the older way to import."""

from parse.nodes import text_of


def required(declarator, source):
    """The imports in `const a = require('m')` and `const { a, b: c } = require('m')`, or None when it is no require().

    `=` stands for whatever the other file shares: one function, or an object with several.
    """
    name, call = declarator.child_by_field_name("name"), declarator.child_by_field_name("value")
    if name is None or call is None or call.type != "call_expression" or not _is_require(call, source):
        return None
    arguments = call.child_by_field_name("arguments").named_children
    if len(arguments) != 1 or arguments[0].type != "string":
        return []
    module = text_of(arguments[0], source).strip("'\"")
    if name.type == "identifier":
        return [(module, "=", text_of(name, source))]
    parts = name.named_children if name.type == "object_pattern" else ()
    return [(module, *names) for names in (_names(part, source) for part in parts) if names]


def _is_require(call, source):
    return text_of(call.child_by_field_name("function"), source) == "require"


def _names(part, source):
    """(name there, name here) of `a` or `b: c`, or None for anything else."""
    if part.type == "shorthand_property_identifier_pattern":
        return text_of(part, source), text_of(part, source)
    if part.type == "pair_pattern" and part.child_by_field_name("value").type == "identifier":
        return text_of(part.child_by_field_name("key"), source), text_of(part.child_by_field_name("value"), source)
    return None
