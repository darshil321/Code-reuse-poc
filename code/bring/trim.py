"""Shorten the comments of code that leaves its project: they tell that project's history, and an agent pays for every line."""

import re

from bring.client_names import name_of
from bring.comments import comments, first_sentence

LANGUAGES = (".ts", ".mts", ".cts", ".tsx", ".js", ".jsx", ".mjs", ".py")
FOR_TOOLS = re.compile(
    r"eslint|biome-|prettier|stylelint|@ts-|tslint|istanbul|\bc8\b|v8 ignore|webpack|@vite|__PURE__|sourceMappingURL|<reference|@jsx|"
    r"noqa|type:\s*ignore|pylint|pragma|mypy:|fmt:|coding[:=]|licen[cs]e|copyright|spdx|/\*!|#!",
    re.I,
)
OF_ITS_PROJECT = re.compile(r"CLAUDE\.md|AGENTS\.md|\brule \d+", re.I)
SHORT = 100


def shortened(path, code, project=None):
    """The same code with every long comment cut down to its first sentence. What a tool or a licence needs stays.

    Comments that name `project`, or the rules it is written by, go: they mean nothing elsewhere.
    """
    if not path.endswith(LANGUAGES):
        return code
    src, out, last, client = code.encode(), [], 0, project and name_of(project)
    for start, end, is_alone in comments(path, src):
        text = _shorter(src[start:end].decode("utf8", "replace"), client)
        if not text and is_alone:  # the whole line goes
            start, end = src.rfind(b"\n", 0, start) + 1, min(len(src), end + 1)
        out += [src[last:start], text.encode()]
        last = end
    return b"".join([*out, src[last:]]).decode("utf8", "replace")


def _shorter(text, client):
    if FOR_TOOLS.search(text):
        return text
    short = "\n" not in text and len(text) <= SHORT
    sentence = text if short else first_sentence(text)
    if not sentence or OF_ITS_PROJECT.search(sentence) or client and client.search(sentence):
        return ""
    if short:
        return text
    if text.startswith("/*"):
        return f"{'/**' if text.startswith('/**') else '/*'} {sentence} */"
    return f"{'#' if text.startswith('#') else '//'} {sentence}"
