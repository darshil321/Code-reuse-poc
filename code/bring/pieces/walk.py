"""Go through the nodes below another one."""

from parse.nodes import text_of


def walk(node, kinds):
    waiting = [node]
    while waiting:
        node = waiting.pop()
        if node.type in kinds:
            yield node
        waiting.extend(node.named_children)


def names(node, kinds, src):
    return frozenset(text_of(found, src) for found in walk(node, kinds))
