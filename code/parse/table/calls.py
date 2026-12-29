"""What a file calls, by the query in the table."""

import re

import tree_sitter as T

from parse.nodes import text_of
from parse.table.grammar import grammar
from parse.table.languages import LANGUAGES

MAX_CALL = 90


def calls(name, root, source):
    if not LANGUAGES[name].calls:
        return []
    found = []
    for _, captured in T.QueryCursor(T.Query(grammar(name), LANGUAGES[name].calls)).matches(root):
        for node in captured.get("f", ()):
            called = re.sub(r"\s+", "", text_of(node, source))[-MAX_CALL:]
            if re.search(r"[\w$?!]$", called):
                found.append((called, node.start_point[0] + 1, node.start_byte))
    return found
