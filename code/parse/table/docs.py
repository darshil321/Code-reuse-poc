"""The comment above a function, in all the ways these languages write one."""

import re

from parse.nodes import text_of

COMMENTS = ("comment", "line_comment", "block_comment", "documentation_comment", "multiline_comment")
BETWEEN_COMMENT_AND_CODE = ("attribute_item", "annotation", "attribute_list", "modifiers")
MAX_DOC = 1200


def doc_above(node, source):
    """The comment that ends right above `node`, attributes and annotations in between allowed."""
    while node.prev_sibling is None and node.parent is not None and node.parent.start_byte == node.start_byte:
        node = node.parent  # the comment stands in front of a wrapper, such as an SQL statement
    found, before, line = [], node.prev_sibling, node.start_point[0]
    while before is not None and line - _last_line(before) <= 1:
        if before.type in COMMENTS:
            found.append(text_of(before, source).rstrip("\n"))
        elif before.type not in BETWEEN_COMMENT_AND_CODE:
            break
        line, before = before.start_point[0], before.prev_sibling
    return clean_doc("\n".join(reversed(found)))


def _last_line(node):
    """A Rust doc comment includes its line break, so it ends at column 0 of the next line."""
    line, column = node.end_point
    return line - 1 if column == 0 and line > node.start_point[0] else line


def clean_doc(comment):
    comment = re.sub(r"\A#!.*\n?", "", comment)  # the interpreter line of a script
    bare = re.sub(r"^\s*(/\*\*?|\*/|\*|//[/!]?|#+|--+)\s?", "", comment, flags=re.M)
    bare = re.sub(r"\*/\s*$|</?\w+>", "", bare)
    return re.sub(r"[ \t]+", " ", bare).strip()[:MAX_DOC]
