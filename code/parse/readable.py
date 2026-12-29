"""The code in a file that holds more than code."""

import json
import re

SCRIPT = re.compile(rb"<script\b[^>]*>(.*?)</script\s*>", re.S | re.I)
NOTEBOOK_COMMAND = re.compile(r"^\s*[%!?].*$", re.M)


def readable(path, source):
    """The code in a file that holds more than code. Line numbers count from here, so every reader must use this."""
    if path.endswith(".ipynb"):
        return _notebook(source)
    if path.endswith((".vue", ".svelte")):
        return _scripts_only(source)
    return source


def _notebook(source):
    """The code cells of a notebook, one after the other, without its shell and magic commands."""
    try:
        cells = json.loads(source).get("cells", [])
        code = ["".join(cell["source"]) for cell in cells if cell.get("cell_type") == "code"]
    except (ValueError, AttributeError, KeyError, TypeError):
        return b""
    return "\n\n".join(NOTEBOOK_COMMAND.sub("", cell) for cell in code).encode()


def _scripts_only(source):
    """Everything outside <script> becomes blank, so the lines keep their numbers."""
    out, end = [], 0
    for script in SCRIPT.finditer(source):
        out += [_blank(source[end : script.start(1)]), script.group(1)]
        end = script.end(1)
    return b"".join([*out, _blank(source[end:])])


def _blank(text):
    return re.sub(rb"[^\n]", b" ", text)
