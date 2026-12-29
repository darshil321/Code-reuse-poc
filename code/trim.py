"""Shorten the comments of code that leaves its project: they tell that project's history, and an agent pays for every line."""
import re

import bring
import extract

LANGUAGES = (".ts", ".mts", ".cts", ".tsx", ".js", ".jsx", ".mjs", ".py")
FOR_TOOLS = re.compile(
    r"eslint|biome-|prettier|stylelint|@ts-|tslint|istanbul|\bc8\b|v8 ignore|webpack|@vite|__PURE__|sourceMappingURL|<reference|@jsx|"
    r"noqa|type:\s*ignore|pylint|pragma|mypy:|fmt:|coding[:=]|licen[cs]e|copyright|spdx|/\*!|#!", re.I)
SENTENCE_END = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\betc)(?<!\bvs)[.!?](?=\s+[^a-z\s]|\s*$)")
OF_ITS_PROJECT = re.compile(r"CLAUDE\.md|AGENTS\.md|\brule \d+", re.I)
SHORT = 100
LONGEST = 160


def _first_sentence(text):
    """What a comment says first, without the marks around it, or an empty text."""
    lines = [re.sub(r"^\s*(/\*+|\*+/|\*(?!\*)|//+|#+)?\s?", "", line) for line in re.sub(r"\*+/\s*$", "", text).split("\n")]
    paragraphs = re.split(r"\n\s*\n", "\n".join(lines).strip())
    words = " ".join(re.split(r"(?m)^\s*@\w+", paragraphs[0])[0].split())
    end = SENTENCE_END.search(words)
    sentence = words[: end.end()] if end else words
    return sentence if len(sentence) <= LONGEST else sentence[:LONGEST].rsplit(" ", 1)[0] + " …"


def _comments(path, src):
    """(start, end) of every comment. Lines of // or # that follow each other are one comment."""
    waiting, found = [extract.parse(path, src).root_node], []
    while waiting:
        node = waiting.pop()
        if node.type == "comment":
            found.append((node.start_byte, node.end_byte))
        waiting.extend(node.children)
    groups = []
    for start, end in sorted(found):
        alone = not src[src.rfind(b"\n", 0, start) + 1 : start].strip()
        between = src[groups[-1][1] : start] if groups else b"x"
        if groups and alone and groups[-1][2] and not between.strip() and between.count(b"\n") == 1 and not src[start:].startswith(b"/*") and not src[groups[-1][0]:].startswith(b"/*"):
            groups[-1] = (groups[-1][0], end, True)
        else:
            groups.append((start, end, alone))
    return groups


def _shorter(text, client):
    if FOR_TOOLS.search(text):
        return text
    short = "\n" not in text and len(text) <= SHORT
    sentence = text if short else _first_sentence(text)
    if not sentence or OF_ITS_PROJECT.search(sentence) or client and client.search(sentence):
        return ""
    if short:
        return text
    if text.startswith("/*"):
        return f"{'/**' if text.startswith('/**') else '/*'} {sentence} */"
    return f"{'#' if text.startswith('#') else '//'} {sentence}"


def comments(path, code, project=None):
    """The same code with every long comment cut down to its first sentence. What a tool or a licence needs stays.

    Comments that name `project`, or the rules it is written by, go: they mean nothing elsewhere.
    """
    if not path.endswith(LANGUAGES):
        return code
    src, out, last, client = code.encode(), [], 0, project and bring.name_of(project)
    for start, end, alone in _comments(path, src):
        text = _shorter(src[start:end].decode("utf8", "replace"), client)
        if not text and alone:  # the whole line goes
            start, end = src.rfind(b"\n", 0, start) + 1, min(len(src), end + 1)
        out += [src[last:start], text.encode()]
        last = end
    return b"".join([*out, src[last:]]).decode("utf8", "replace")
