"""Word counts, made once per project and joined when a search index is loaded."""

from collections import namedtuple

import numpy as np

# One project's word counts: documents are rows. words[i] is the word of column i.
Counts = namedtuple("Counts", "words starts columns values")


def count_words(documents):
    """documents: one {word: weighted count} per document."""
    vocabulary, starts, columns, values = {}, [0], [], []
    for frequencies in documents:
        for word, count in frequencies.items():
            columns.append(vocabulary.setdefault(word, len(vocabulary)))
            values.append(count)
        starts.append(len(columns))
    return Counts(
        list(vocabulary), np.array(starts, np.int64), np.array(columns, np.int32), np.array(values, np.float32)
    )


def join(parts):
    """The counts of several projects as one, as if their documents had been counted together."""
    vocabulary, offset = {}, 0
    starts, columns, values = [np.zeros(1, np.int64)], [np.zeros(0, np.int32)], [np.zeros(0, np.float32)]
    for part in parts:
        place = np.array([vocabulary.setdefault(word, len(vocabulary)) for word in part.words], np.int32)
        columns.append(place[part.columns])
        values.append(part.values)
        starts.append(part.starts[1:] + offset)
        offset += part.starts[-1]
    return Counts(vocabulary, *map(np.concatenate, (starts, columns, values)))
