"""What can be read off one node of a syntax tree."""

import hashlib
import re

COMMENTS = ("comment", "line_comment", "block_comment")
MAX_DOC, MAX_SIGNATURE = 1200, 400


def text_of(node, source):
    return source[node.start_byte : node.end_byte].decode("utf8", "replace")


def comment_above(node, source):
    """The comment that ends right above `node`."""
    found, before, line = [], node.prev_sibling, node.start_point[0]
    while before is not None and before.type in COMMENTS and line - before.end_point[0] <= 1:
        found.append(text_of(before, source))
        line, before = before.start_point[0], before.prev_sibling
    return clean_doc("\n".join(reversed(found)))


def clean_doc(comment):
    """A comment without the marks around it."""
    bare = re.sub(r"^\s*(/\*\*?|\*/|\*|//+|#+)\s?", "", comment, flags=re.M)
    bare = re.sub(r"\*/\s*$", "", bare)
    return re.sub(r"[ \t]+", " ", bare).strip()[:MAX_DOC]


def signature(node, source):
    """Everything in front of the body, on one line."""
    body = node.child_by_field_name("body")
    end = body.start_byte if body is not None else min(node.end_byte, node.start_byte + MAX_SIGNATURE)
    return one_line(source[node.start_byte : end].decode("utf8", "replace")).strip(" {:")[:MAX_SIGNATURE]


def one_line(text):
    return re.sub(r"\s+", " ", text)


def body_hash(code):
    """The same for two pieces of code that differ only in their blanks."""
    return hashlib.sha1(re.sub(r"\s+", "", code).encode()).hexdigest()[:16]
