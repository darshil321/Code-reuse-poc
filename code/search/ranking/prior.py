"""What the graph knows about a function before the request is looked at."""

import math

NEAR_WEIGHT = 0.5
USERS_WEIGHT = 0.25


def prior(row, file):
    """How likely a function is to be the one people reuse, before looking at the request."""
    trust = 1 + USERS_WEIGHT * math.log1p(row["users"]) / 3
    trust += 0.15 * row["exported"] + 0.05 * row["has_test"] + 0.05 * bool(row["doc"])
    reachable = (1 if row["exported"] else 0.7) * (1 if row["users"] else 0.75)
    return trust * reachable * (1 + NEAR_WEIGHT * nearness(row["path"], file))


def nearness(path, file):
    """Share of the edited file's folders that `path` sits under, 0 to 1."""
    folders = file.split("/")[:-1]
    shared = 0
    for mine, theirs in zip(path.split("/"), folders):
        if mine != theirs:
            break
        shared += 1
    return shared / max(1, len(folders))
