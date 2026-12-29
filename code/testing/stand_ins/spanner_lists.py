"""The ranked lists of the stand-in for Spanner."""

import numpy as np

from spanner.store.lookups import LONGEST, ByMeaning, ByWords


def is_in(scope, row):
    in_repo = row["repo"] == scope.only if scope.only else row["repo"] not in scope.without
    return in_repo and scope.lang in (None, row["lang"])


def best(rows, lookup):
    if isinstance(lookup, ByMeaning):
        scores = [float(np.dot(row[lookup.column], lookup.vector)) for row in rows]
    elif isinstance(lookup, ByWords):
        counts = [row[lookup.column].split() for row in rows]
        scores = [sum(worth * words.count(word) for word, worth in lookup.weights.items()) for words in counts]
    else:
        scores = [(1 + row["exported"]) * row["users"] + 1 if row["name_key"] in lookup.keys else 0 for row in rows]
    found = sorted((-score, row["id"]) for score, row in zip(scores, rows, strict=True) if score > 0)
    return [id_ for _, id_ in found[: LONGEST[type(lookup)]]]
