"""`module.exports` and `exports.name`, the older way to export."""

from parse.nodes import comment_above, text_of
from parse.scripts.names import FUNCTIONS, file_name, wrapped_name


def read_assignment(node, found):
    for shared, value in _assigned(node, found.source):
        is_function = value.type in FUNCTIONS
        if is_function:
            name = shared or file_name(found.path)
            found.add(name, "function", value, node, comment_above(node, found.source), True)
        known = _known_name(value, found.source)
        found.shared.update([known] if known else [])
        if shared is None:
            found.default = known or (found.symbols[-1]["name"] if is_function else None)


def _known_name(value, source):
    """What the shared value is called inside the file."""
    if value.type == "shorthand_property_identifier":
        return text_of(value, source)
    return wrapped_name(value, source)


def _assigned(statement, source):
    """(shared name, value) of `exports.a = …`, `module.exports.a = …` and `module.exports = …`, there with name None."""
    change = statement.named_children[0] if statement.named_children else None
    if change is None or change.type != "assignment_expression":
        return []
    target, value = text_of(change.child_by_field_name("left"), source), change.child_by_field_name("right")
    if target != "module.exports":
        name = target.removeprefix("module.").removeprefix("exports.")
        is_shared = target in (f"exports.{name}", f"module.exports.{name}") and name.isidentifier()
        return [(name, value)] if is_shared else []
    return _of_object(value, source) if value.type == "object" else [(None, value)]


def _of_object(value, source):
    """`module.exports = { a, b: c }`"""
    short = [part for part in value.named_children if part.type == "shorthand_property_identifier"]
    pairs = [part for part in value.named_children if part.type == "pair"]
    named = [(text_of(pair.child_by_field_name("key"), source), pair.child_by_field_name("value")) for pair in pairs]
    return [(text_of(part, source), part) for part in short] + named
