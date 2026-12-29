"""BM25 over weighted fields."""

import numpy as np
from scipy.sparse import csr_matrix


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
