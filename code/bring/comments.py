"""Find the comments of a file, and what one says first."""

import re

from parse.trees import parse

SENTENCE_END = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\betc)(?<!\bvs)[.!?](?=\s+[^a-z\s]|\s*$)")
LONGEST = 160


def comments(path, src):
    """[start, end, whether nothing else is on its line] of every comment. Lines of // or # that follow each other are one."""
    groups = []
    for start, end in sorted(_places(path, src)):
        is_alone = not src[src.rfind(b"\n", 0, start) + 1 : start].strip()
        if is_alone and groups and _goes_on(groups[-1], start, src):
            groups[-1] = (groups[-1][0], end, True)
        else:
            groups.append((start, end, is_alone))
    return groups


def _places(path, src):
    waiting = [parse(path, src).root_node]
    while waiting:
        node = waiting.pop()
        if node.type == "comment":
            yield node.start_byte, node.end_byte
        waiting.extend(node.children)


def _goes_on(last, start, src):
    """Whether the comment at `start` is the next line of the last one."""
    last_start, last_end, was_alone = last
    between = src[last_end:start]
    is_next_line = not between.strip() and between.count(b"\n") == 1
    is_block = src.startswith(b"/*", start) or src.startswith(b"/*", last_start)
    return was_alone and is_next_line and not is_block


def first_sentence(text):
    """What a comment says first, without the marks around it, or an empty text."""
    lines = [
        re.sub(r"^\s*(/\*+|\*+/|\*(?!\*)|//+|#+)?\s?", "", line) for line in re.sub(r"\*+/\s*$", "", text).split("\n")
    ]
    paragraphs = re.split(r"\n\s*\n", "\n".join(lines).strip())
    words = " ".join(re.split(r"(?m)^\s*@\w+", paragraphs[0])[0].split())
    end = SENTENCE_END.search(words)
    sentence = words[: end.end()] if end else words
    return sentence if len(sentence) <= LONGEST else sentence[:LONGEST].rsplit(" ", 1)[0] + " …"
