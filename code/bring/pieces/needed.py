"""Which statements of a file a piece of it cannot do without."""

import re

from bring.pieces.kinds import CHANGING, OWN_SCOPE
from bring.pieces.shares import export_list
from parse.nodes import text_of


def needed(statements, wanted, src):
    """The places of all statements that the names in `wanted` cannot do without."""
    chosen, known, asked = set(), set(), set(wanted)
    made_here = frozenset().union(*(statement.declares for statement in statements))
    while asked:
        known |= asked & made_here
        new = {
            place
            for place, statement in enumerate(statements)
            if place not in chosen
            and not statement.is_import
            and (statement.declares & asked or _belongs(statement, known, wanted, src))
        }
        chosen |= new
        whole = [
            statements[place] for place in new if not export_list(statements[place])
        ]  # of a list only one name stays
        asked = frozenset().union(*(statement.uses | statement.declares for statement in whole)) & made_here - known
    return chosen


def _belongs(statement, known, wanted, src):
    """Whether a statement without a name of its own goes along: `Tag.displayName = …`, `export default Tag`, 'use client'."""
    node = statement.node
    if node.type == "export_statement":
        return not statement.declares and node.child_by_field_name("source") is None and bool(wanted & statement.uses)
    if node.type not in CHANGING or statement.declares:
        return False
    if node.named_children and node.named_children[0].type == "string":
        return statement.start == 0
    return bool(_changes(node, src) & known)


def _changes(node, src):
    """The names that get a value in a statement: `Tag` in `Tag.displayName = …`, `store` in `if (a) store = b`."""
    waiting, names = [node], set()
    while waiting:
        node = waiting.pop()
        if node.type == "assignment_expression":
            left = text_of(node.child_by_field_name("left"), src)
            names.add(re.split(r"[.\[]", left)[0].strip())
        waiting.extend(child for child in node.named_children if child.type not in OWN_SCOPE)
    return names
