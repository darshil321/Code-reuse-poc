"""Read a TypeScript or JavaScript file from top to bottom."""

from parse.nodes import comment_above
from parse.scripts.commonjs import read_assignment
from parse.scripts.declarations import read_declaration
from parse.scripts.exports import read_export
from parse.scripts.imports import read_import

STATEMENTS = {"export_statement": read_export, "import_statement": read_import, "expression_statement": read_assignment}


def read_script(root, found):
    for node in root.named_children:
        if node.type in STATEMENTS:
            STATEMENTS[node.type](node, found)
        else:
            read_declaration(node, node, False, comment_above(node, found.source), found)
    _mark_shared(found)


def _mark_shared(found):
    """`export { price }` at the end of a file makes a function public that was read before."""
    for symbol in found.symbols:
        if symbol["name"] in found.shared and not symbol["parent"]:
            symbol["exported"] = True
