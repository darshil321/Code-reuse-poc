"""Did the agent do what it committed to?"""

import re

from agent.check.change import Change
from agent.check.copies import copies
from agent.check.reuse import check_reuse


def check(repo, path, old, new, must_call=None, hide=(), todo_id=None, why=""):
    """(passed, messages). must_call: path#name of the locked function. why: what the agent says about code of its own."""
    change = Change(path, old, new)
    if change.breaks_the_file():
        return False, ["the new file does not parse"]
    if not change.changed:
        return _without_change(change, must_call)
    if _still_marked(new, todo_id):
        return False, ["the TODO marker is still there"]
    problems, facts = check_reuse(change, must_call, why) if must_call else ([], [])
    problems = problems + copies(change, repo, hide)
    return not problems, facts + problems


def _without_change(change, must_call):
    """Fine when the stub was replaced by an import of the locked function."""
    imported = {name for _, there, here in change.imports for name in (there, here)}
    if change.gone and must_call and _name(must_call) in imported:
        gone = ", ".join(name for _, name in change.gone)
        return True, [f"{gone} removed, {must_call.split('#')[1]} imported instead"]
    return False, ["nothing changed in the file"]


def _name(symbol):
    return symbol.split("#")[1].split(".")[-1]


def _still_marked(new, todo_id):
    marker = re.escape(todo_id) if todo_id else r"\w+"
    return bool(re.search(rf"TODO\({marker}\)", new))
