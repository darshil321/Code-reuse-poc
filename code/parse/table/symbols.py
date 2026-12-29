"""Functions and types of the languages in the table."""

import re

from parse.nodes import body_hash
from parse.table.docs import doc_above
from parse.table.languages import C_TYPES, LANGUAGES
from parse.table.names import name_of

CONTAINERS_ONLY = ("impl_item", "companion_object")  # their functions count, they themselves are no type of their own
MAX_SIGNATURE = 400


def symbols(name, root, source):
    language, found, waiting = LANGUAGES[name], [], [(root, None)]
    while waiting:
        node, parent = waiting.pop()
        is_type = node.type in language.types
        called = _name(node, source) if is_type or node.type in language.functions else None
        if called and node.type not in CONTAINERS_ONLY:
            kind = "class" if is_type else "method" if parent else "function"
            found.append(_symbol(node, source, called, kind, parent, language.private))
        inside = called if called and is_type else parent
        waiting.extend((child, inside) for child in reversed(node.named_children))
    return found


def _name(node, source):
    """None for `struct user *x;`, which only mentions a type."""
    only_mentioned = node.type in C_TYPES and node.child_by_field_name("body") is None
    return None if only_mentioned else name_of(node, source)


def _symbol(node, source, name, kind, parent, private):
    first, last = _whole(node)
    code, signature = source[first.start_byte : last.end_byte].decode("utf8", "replace"), _signature(first, source)
    return {
        "name": name,
        "kind": kind,
        "parent": parent,
        "sig": signature,
        "doc": doc_above(first, source),
        "exported": not (private and re.search(private, signature)),
        "line": first.start_point[0] + 1,
        "end": last.end_point[0] + 1,
        "hash": body_hash(code),
        "b0": first.start_byte,
        "b1": last.end_byte,
    }


def _whole(node):
    """Dart keeps signature and body side by side; everywhere else the node is the whole function."""
    if node.type != "function_signature":
        return node, node
    outer = node.parent if node.parent.type == "method_signature" else node
    after = outer.next_named_sibling
    return outer, after if after is not None and after.type == "function_body" else outer


def _signature(node, source):
    body = _body(node)
    end = body.start_byte if body is not None else min(node.end_byte, node.start_byte + MAX_SIGNATURE)
    return re.sub(r"\s+", " ", source[node.start_byte : end].decode("utf8", "replace")).strip(" {:=")[:MAX_SIGNATURE]


def _body(node):
    kinds = ("function_body", "class_body", "enum_class_body", "body", "field_declaration_list")
    return node.child_by_field_name("body") or next(
        (child for child in node.named_children if child.type in kinds), None
    )
