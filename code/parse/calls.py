"""What a file calls, in the languages whose imports are followed."""

import re

import tree_sitter

from parse.nodes import text_of
from parse.trees import GRAMMARS

MAX_CALL, MAX_OBJECT = 90, 60
SCRIPT = "(call_expression function: (_) @f) (new_expression constructor: (_) @f)"
JSX = "(jsx_opening_element name: (_) @f) (jsx_self_closing_element name: (_) @f)"
CALLS = {
    "ts": SCRIPT,
    "tsx": f"{SCRIPT} {JSX}",
    "go": "(call_expression function: (_) @f)",
    "py": "(call function: (_) @f)",
    "java": "(method_invocation) @f (object_creation_expression type: (_) @f)",
}
QUERIES = {language: tree_sitter.Query(GRAMMARS[language], query) for language, query in CALLS.items()}


def calls(language, root, source):
    """(what is called, line, byte) of every call."""
    found = []
    for _, captured in tree_sitter.QueryCursor(QUERIES[language]).matches(root):
        for node in captured.get("f", []):
            called = re.sub(r"\s+", "", _called(node, source))[-MAX_CALL:]
            if re.search(r"[\w$]$", called):
                found.append((called, node.start_point[0] + 1, node.start_byte))
    return found


def _called(node, source):
    if node.type != "method_invocation":
        return text_of(node, source)
    before = node.child_by_field_name("object")
    name = text_of(node.child_by_field_name("name"), source)
    return f"{text_of(before, source)[-MAX_OBJECT:]}.{name}" if before else name
