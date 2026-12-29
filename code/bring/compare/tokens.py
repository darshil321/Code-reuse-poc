"""Code without everything that makes no difference."""

from bring.pieces.statement import statements

WHOLE = ("string", "template_string", "regex", "jsx_text")  # nothing in these is a comment or a mere line break
WITHOUT_MEANING = (";", "export", "default")


def tokens(path, code):
    """The words and signs of some code without its imports. Comments, line breaks, kinds of quotes and trailing commas do not count."""
    waiting, found = [statement.node for statement in reversed(statements(path, code)) if not statement.is_import], []
    while waiting:
        node = waiting.pop()
        if node.type == "comment":
            continue
        if node.children and node.type not in WHOLE:
            if node.type.endswith("_statement") and node.type != "export_statement":
                found.append(node.type)  # after a bare `return` the next line is a statement of its own
            waiting.extend(reversed(node.children))
            continue
        text = _text(node)
        if text in (")", "]", "}") and found and found[-1] == ",":
            found.pop()
        found.append(text)
    return [token for token in found if token not in WITHOUT_MEANING]


def _text(node):
    text = node.text.decode("utf8", "replace")
    if node.type == "string":
        return f"'{text[1:-1]}'"
    return " ".join(text.split()) if node.type == "jsx_text" else text
