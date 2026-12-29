"""The final order of functions that were found by their words: the same formula as search/bm25.py, for a few rows.

Spanner's own score does not know how rare a word is in this code. So Spanner only picks the candidates.
"""

import math
from collections import Counter

from indexed.words.text import tokens
from spanner.store.lookups import IDENTIFIERS, WORDS

SATURATION = 1.2
LENGTH_COUNTS = {WORDS: 0.6, IDENTIFIERS: 0.4}
MOST_WORDS = 12  # the rarest of a question pick the candidates; the common ones are in millions of functions


def rarest(corpus, side, query):
    """{word: worth} of the words that say most. query: {word: weight}"""
    worth = {word: weight * corpus.rarity(side, word) for word, weight in query.items()}
    best = sorted((word for word in worth if worth[word]), key=lambda word: (-worth[word], word))[:MOST_WORDS]
    return {word: worth[word] for word in best}


def by_words(corpus, counted, query):
    """{id: score}. counted: {id: the weighted words of a function}"""
    return {id_: _bm25(corpus, WORDS, counts, query) for id_, counts in counted.items()}


def by_identifiers(corpus, rows, code):
    """The same, by {id: function}, for functions that use the same identifiers as `code`. Long ones count less: they use everything."""
    query = Counter(set(tokens(code)))
    scores = {}
    for id_, row in rows.items():
        words = dict.fromkeys(row["identifiers"].split(), 1)
        size_penalty = math.sqrt(8 + math.sqrt(row["identifier_chars"]))
        scores[id_] = _bm25(corpus, IDENTIFIERS, words, query) / size_penalty
    return scores


def _bm25(corpus, side, counts, query):
    share = LENGTH_COUNTS[side]
    norm = SATURATION * (1 - share + share * sum(counts.values()) / corpus.mean_length(side))
    return sum(
        weight * corpus.rarity(side, word) * counts[word] * (SATURATION + 1) / (counts[word] + norm)
        for word, weight in query.items()
        if word in counts
    )
