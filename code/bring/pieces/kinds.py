"""Which files and syntax nodes are treated how."""

from parse.scripts.names import FUNCTIONS

COMMENT = "comment"
IMPORTS = ("import_statement", "import_from_statement", "future_import_statement")
USES = {"identifier", "type_identifier", "shorthand_property_identifier"}
BINDS = {"identifier", "type_identifier", "shorthand_property_identifier_pattern"}
IN_PIECES = (".ts", ".mts", ".cts", ".tsx", ".js", ".jsx", ".mjs", ".py")  # of other languages the whole file comes
SCRIPTS = (".ts", ".mts", ".cts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte")
BLOCKS = ("if_statement", "try_statement", "with_statement", "for_statement", "while_statement")
CHANGING = (*BLOCKS, "expression_statement", "for_in_statement", "switch_statement")
OWN_SCOPE = (*FUNCTIONS, "function_declaration", "class_declaration", "method_definition")


def is_script(path):
    return path.endswith(SCRIPTS)
