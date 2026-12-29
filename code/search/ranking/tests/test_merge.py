"""Several lists become one, and a part of it is put in another order."""

import pytest

from search.ranking.merge import merge, order, rerank
from search.ranking.weights import FAMILIES, REQUEST_ONLY, WITH_TERMS


def test_merge_adds_weighted_votes_and_ignores_unknown_signals():
    scores = merge({"names": [7, 8], "words": [8], "mystery": [9]}, WITH_TERMS)
    assert scores[7] == pytest.approx(3 / 21)
    assert scores[8] == pytest.approx(3 / 22 + 0.5 / 21)
    assert 9 not in scores


def test_every_phrase_uses_the_phrase_weight():
    scores = merge({"phrase_0": [1], "phrase_12": [1]}, WITH_TERMS)
    assert scores[1] == pytest.approx(2 * 0.5 / 21)


def test_every_weighted_signal_belongs_to_a_family():
    assert set(WITH_TERMS) | set(REQUEST_ONLY) <= set(FAMILIES)


def test_order_breaks_ties_the_same_way_every_time():
    assert order({3: 1.0, 1: 1.0, 2: 2.0}) == [2, 1, 3]


def test_rerank_moves_only_the_scored_head():
    assert rerank([1, 2, 3, 4], {1: 0.1, 2: 0.9}, weight=5) == [2, 1, 3, 4]
    assert rerank([1, 2, 3], {1: 0.1, 2: 0.9}, weight=0) == [1, 2, 3]
