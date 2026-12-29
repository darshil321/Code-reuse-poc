"""BM25 over weighted fields. Word counts are made once per project; projects are joined when a search index is loaded."""
from collections import namedtuple

import numpy as np
from scipy.sparse import csr_matrix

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
    return Counts(list(vocabulary), np.array(starts, np.int64), np.array(columns, np.int32), np.array(values, np.float32))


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


class BM25:
    def __init__(self, counts, k=1.2, b=0.6):
        """counts: from count_words() or join()."""
        self.vocabulary = counts.words if isinstance(counts.words, dict) else {w: i for i, w in enumerate(counts.words)}
        shape = (len(counts.starts) - 1, len(self.vocabulary))
        row_of_entry = np.repeat(np.arange(shape[0]), np.diff(counts.starts))
        lengths = np.bincount(row_of_entry, weights=counts.values, minlength=shape[0])
        seen_in = np.bincount(counts.columns, minlength=shape[1])
        self.idf = np.log(1 + (shape[0] - seen_in + 0.5) / (seen_in + 0.5)).astype(np.float32)
        length_norm = k * (1 - b + b * lengths / max(lengths.mean() if len(lengths) else 0, 1e-9))
        saturated = counts.values * (k + 1) / (counts.values + length_norm[row_of_entry].astype(np.float32))
        self.matrix = csr_matrix((saturated, counts.columns, counts.starts), shape=shape).tocsc()

    def score(self, query):
        """query: {word: weight}. Returns one score per document."""
        total = np.zeros(self.matrix.shape[0], np.float32)
        for word, weight in query.items():
            column = self.vocabulary.get(word)
            if column is None:
                continue
            start, end = self.matrix.indptr[column], self.matrix.indptr[column + 1]
            total[self.matrix.indices[start:end]] += self.matrix.data[start:end] * self.idf[column] * weight
        return total
