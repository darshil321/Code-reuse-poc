"""The word counts of a project, packed into arrays."""

from collections import Counter

import numpy as np

from indexed.words.counts import Counts, count_words
from indexed.words.text import tokens

FIELD_WEIGHTS = {"name": 3, "doc": 1.5, "parent": 1, "signature": 0.7, "path": 0.7}
DOC_CHARS = 600


def word_arrays(rows):
    """The word counts to store for `rows`, which must have been loaded with their idents."""
    fields = count_words(field_counts(row) for row in rows)
    identifiers = count_words(Counter(set(tokens(row["idents"]))) for row in rows)
    return {
        **_pack("field", fields),
        **_pack("identifier", identifiers),
        "identifier_chars": np.array([len(row["idents"]) for row in rows], np.int32),
    }


def field_counts(row):
    counts = Counter()
    for word in tokens(row["name"]):
        counts[word] += FIELD_WEIGHTS["name"]
    for word in tokens(row["parent"]):
        counts[word] += FIELD_WEIGHTS["parent"]
    for word in tokens(row["doc"][:DOC_CHARS]):
        counts[word] += FIELD_WEIGHTS["doc"]
    for word in set(tokens(row["signature"])):
        counts[word] += FIELD_WEIGHTS["signature"]
    for word in set(tokens("/".join(row["path"].split("/")[-4:]))):
        counts[word] += FIELD_WEIGHTS["path"]
    return counts


def _pack(name, counts):
    joined = np.frombuffer("\n".join(counts.words).encode(), np.uint8)
    return {
        f"{name}_words": joined,
        f"{name}_starts": counts.starts,
        f"{name}_columns": counts.columns,
        f"{name}_values": counts.values,
    }


def unpack(name, stored):
    joined = stored[f"{name}_words"].tobytes().decode()
    return Counts(
        joined.split("\n") if joined else [], *(stored[f"{name}_{part}"] for part in ("starts", "columns", "values"))
    )
