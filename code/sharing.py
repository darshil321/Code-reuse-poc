"""How a JavaScript or TypeScript file shares its code besides `export const` and `import`: by default, or with require()."""
import os
import re

WRAPPERS = re.compile(r"^(memo|forwardRef|observer|with[A-Z]\w*)$")
FUNCTIONS = ("arrow_function", "function_expression", "function")


def file_name(path):
    """What people call the one thing a file is about: its own name, or its folder's for an index file."""
    stem, folder = os.path.splitext(os.path.basename(path))[0], os.path.basename(os.path.dirname(path))
    return folder if stem in ("index", "+page", "+layout") and folder else stem


def _text(node, source):
    return source[node.start_byte : node.end_byte].decode("utf8", "replace")


def wrapped_name(node, source):
    """`Card` in `Card`, `memo(withTheme(Card))` and `connect(state)(Card)`; None when there is no such name.

    What other calls return is something else than what they are given: `createStore(reducer)` is not `reducer`.
    """
    if node is not None and node.type == "identifier":
        return _text(node, source)
    called, inside = (node and node.child_by_field_name(field) for field in ("function", "arguments"))
    if node is None or node.type != "call_expression" or called is None or inside is None:
        return None
    wraps, in_two_steps = WRAPPERS.match(_text(called, source).split(".")[-1]), called.type == "call_expression"
    first = next((argument for argument in inside.named_children if argument.type != "comment"), None)
    name = wrapped_name(first, source) if wraps or in_two_steps else None
    return name if wraps or name and name[0].isupper() else None


def required(declarator, source):
    """The imports in `const a = require('m')` and `const { a, b: c } = require('m')`, or None when it is no require().

    `=` stands for whatever the other file shares: one function, or an object with several.
    """
    name, call = declarator.child_by_field_name("name"), declarator.child_by_field_name("value")
    if name is None or call is None or call.type != "call_expression" or _text(call.child_by_field_name("function"), source) != "require":
        return None
    arguments = call.child_by_field_name("arguments").named_children
    if len(arguments) != 1 or arguments[0].type != "string":
        return []
    module = _text(arguments[0], source).strip("'\"")
    if name.type == "identifier":
        return [(module, "=", _text(name, source))]
    found = []
    for part in name.named_children if name.type == "object_pattern" else ():
        if part.type == "shorthand_property_identifier_pattern":
            found.append((module, _text(part, source), _text(part, source)))
        elif part.type == "pair_pattern" and part.child_by_field_name("value").type == "identifier":
            found.append((module, _text(part.child_by_field_name("key"), source), _text(part.child_by_field_name("value"), source)))
    return found


def assigned(statement, source):
    """(shared name, value node) pairs of `exports.a = ...`, `module.exports.a = ...` and `module.exports = ...` (name None)."""
    change = statement.named_children[0] if statement.type == "expression_statement" and statement.named_children else None
    if change is None or change.type != "assignment_expression":
        return []
    target, value = _text(change.child_by_field_name("left"), source), change.child_by_field_name("right")
    if target != "module.exports":
        name = target.removeprefix("module.").removeprefix("exports.")
        return [(name, value)] if target in (f"exports.{name}", f"module.exports.{name}") and name.isidentifier() else []
    if value.type != "object":
        return [(None, value)]
    pairs = [part for part in value.named_children if part.type == "pair"]
    short = [part for part in value.named_children if part.type == "shorthand_property_identifier"]
    return [(_text(part, source), part) for part in short] + [
        (_text(part.child_by_field_name("key"), source), part.child_by_field_name("value")) for part in pairs]
