"""Whether the changed code really uses the function that the agent locked."""

import difflib
import re

from parse.file_kinds import family_of

IMPORT = re.compile(r"^\s*(import\b[^;]*?['\"][^'\"\n]+['\"];?|from\s+\S+\s+import\s+(\([^)]*\)|.*))", re.M)
COMMENT = re.compile(r"\s*(//|#|\*|/\*)")
FOLLOWS_IMPORTS = ("typescript", "python", "java")  # elsewhere a call needs no import, or we cannot read it
MOST_OWN_LINES, SHORTEST_REASON = 30, 60


def check_reuse(change, must_call, why):
    """(problems, facts)"""
    path, _, symbol = must_call.partition("#")
    name = symbol.split(".")[-1]
    problems, facts = [], []
    called = _uses(change, name)
    if not called:
        problems.append(f"locked function {name} is not called in the changed code")
    elif family_of(change.path) in FOLLOWS_IMPORTS and path != change.path:
        module = _imported_from(change, name, called)
        (facts if module else problems).append(
            f"calls {name}, imported from {module}" if module else f"{name} is called but not imported"
        )
    else:
        facts.append(f"calls {name}")
    own_lines = _own_lines(change)
    if own_lines > MOST_OWN_LINES and len(why) < SHORTEST_REASON:
        problems.append(
            f"{own_lines} new lines around one call to {name}: the lock covers a small part. Lock the function that does "
            "the main job, or submit with --why saying what was searched for the rest"
        )
    if change.is_new(name):
        problems.append(f"a new local function is also called {name}: that is a re-write, not a reuse")
    return problems, facts


def _uses(change, name):
    """The calls of the function, or its bare name when it is passed as a value or used as JSX."""
    local = [here for _, there, here in change.imports if there == name] + [name]
    called = [call for call in change.calls() if re.split(r"\?\.|\.", call)[-1] in local]
    if called or family_of(change.path) == "go":
        return called
    code = IMPORT.sub("", change.code())  # importing it is not using it
    return [name] if re.search(rf"\b({'|'.join(map(re.escape, local))})\b", code) else []


def _imported_from(change, name, called):
    for module, there, here in change.imports:
        if name in (there, here) or (there == "*" and any(call.startswith(here + ".") for call in called)):
            return module
    return None


def _own_lines(change):
    """How many lines came in, without comments and blank ones."""
    compared = difflib.unified_diff(change.old.splitlines(), change.new.splitlines(), n=0, lineterm="")
    added = [line[1:] for line in compared if line.startswith("+") and not line.startswith("+++")]
    return sum(1 for line in added if line.strip() and not COMMENT.match(line))
