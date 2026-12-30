"""Whether a changed function is nearly the same as an existing one."""

from parse.file_kinds import family_of
from tools import client

MOST_ALIKE, SHORTEST_LINES = 0.45, 5


def copies(change, repo, hide):
    """One text per function that is a near copy. hide: (path, name) of functions that do not count."""
    hide, language, found = [list(symbol) for symbol in hide], family_of(change.path), []
    for key in change.changed:
        symbol, code = change.after[key]
        if symbol["end"] - symbol["line"] + 1 < SHORTEST_LINES:
            continue
        nearest = client.call("near_copy", repo=repo, src=code, lang=language, hide=hide) or []
        alike = [
            (share, other) for share, other in nearest if share >= MOST_ALIKE and other != f"{change.path}#{key[1]}"
        ]
        found += [f"{key[1]} is a near copy ({share:.0%}) of {other}" for share, other in alike[:1]]
    return found
