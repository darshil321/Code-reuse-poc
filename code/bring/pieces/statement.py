"""A file as the list of statements at its top."""

from dataclasses import dataclass
from functools import lru_cache

from bring.pieces.declared import declared
from bring.pieces.imported import imported
from bring.pieces.kinds import COMMENT, IMPORTS, USES
from bring.pieces.walk import names
from parse.trees import parse

PARSED = 64  # files that are kept as statements: a feature is looked at several times


@dataclass(frozen=True)
class Statement:
    node: object
    text: str
    start: int
    end: int
    declares: frozenset
    uses: frozenset
    imports: tuple = ()  # (module, name, local name, text of the part)

    @property
    def is_import(self):
        return self.node.type in IMPORTS


def statements(path, code):
    """The statements at the top of a file, in order. `start` and `end` count bytes."""
    return parsed(path, code.encode())


@lru_cache(PARSED)
def parsed(path, src):
    """Every statement at the top of the file, with the comment that belongs to it."""
    found, children = [], [child for child in parse(path, src).root_node.children if child.is_named]
    for place, node in enumerate(children):
        if node.type != COMMENT:
            start, end = _start(node, children[:place]), _end(node, children[place + 1 :])
            text = src[start:end].decode("utf8", "replace")
            uses = names(node, USES, src)
            found.append(Statement(node, text, start, end, declared(node, path, src), uses, imported(node, src)))
    return tuple(found)


def _start(node, before):
    """Where the comments right above a statement begin."""
    first = node
    for above in reversed(before):
        is_near = first.start_point[0] - above.end_point[0] <= 1
        alone_on_its_line = above.prev_sibling is None or above.prev_sibling.end_point[0] < above.start_point[0]
        if above.type != COMMENT or not is_near or not alone_on_its_line:
            break
        first = above
    return first.start_byte


def _end(node, after):
    """Where a comment behind a statement, on the same line, ends."""
    follows = after and after[0].type == COMMENT and after[0].start_point[0] == node.end_point[0]
    return after[0].end_byte if follows else node.end_byte
