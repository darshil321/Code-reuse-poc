"""Go source files."""

import re

from parse.nodes import comment_above


def read_go(root, found):
    for node in root.named_children:
        if node.type in STATEMENTS:
            STATEMENTS[node.type](node, found)


def _function(node, found):
    name = found.text(node.child_by_field_name("name"))
    found.add(name, "function", node, node, comment_above(node, found.source), name[0].isupper())


def _method(node, found):
    name, receiver = found.text(node.child_by_field_name("name")), _receiver(node, found)
    public = name[0].isupper() and receiver[:1].isupper()
    found.add(name, "method", node, node, comment_above(node, found.source), public, receiver)


def _receiver(node, found):
    """`Cart` in `func (c *Cart) Add()` and in `func (Cart) Add()`."""
    words = re.findall(r"\w+", found.text(node.child_by_field_name("receiver")))
    words = [word for word in words if word[0].isalpha()]
    return words[1] if len(words) > 1 else words[0] if words else ""


def _imports(node, found):
    waiting = [node]
    while waiting:
        node = waiting.pop()
        if node.type == "import_spec":
            found.imports.append(_import(node, found))
        else:
            waiting.extend(node.named_children)


def _import(node, found):
    path, alias = found.text(node.child_by_field_name("path")).strip('"`'), node.child_by_field_name("name")
    return path, "*", found.text(alias) if alias else path.rsplit("/", 1)[-1]


STATEMENTS = {"function_declaration": _function, "method_declaration": _method, "import_declaration": _imports}
