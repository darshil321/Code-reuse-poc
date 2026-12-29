"""Word search."""

from collections import Counter

import numpy as np

from indexed.words.counts import count_words, join
from search.bm25 import BM25


def test_bm25_prefers_the_rare_word_and_ignores_unknown_ones():
    index = BM25(count_words([{"get": 1, "price": 1}, {"get": 1, "user": 1}, {"get": 1, "team": 1}]))
    scores = index.score(Counter(["get", "price", "unheard"]))
    assert int(np.argmax(scores)) == 0
    assert index.score({"unheard": 1}).sum() == 0


def test_bm25_on_an_empty_index():
    assert len(BM25(count_words([])).score({"a": 1})) == 0


def test_words_counted_apart_and_joined_score_like_words_counted_together():
    documents = [Counter(text.split()) for text in ("a b b", "", "c a", "d d e a", "b c")]
    together = BM25(count_words(documents))
    joined = BM25(join([count_words(documents[:2]), count_words([]), count_words(documents[2:])]))
    for query in ({"a": 1}, {"b": 2, "d": 1}, {"unknown": 1}):
        np.testing.assert_allclose(joined.score(query), together.score(query))
