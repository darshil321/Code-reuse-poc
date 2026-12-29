"""What the second model changes in the order."""

import numpy as np

from search.finder import Finder
from testing.stand_ins.fake_embedder import FakeEmbedder

PRICE = "src/money/formatPrice.ts#formatPrice"


def symbols(results):
    return [result["symbol"] for result in results]


def test_reranker_can_change_the_order(shop):
    class LikesPrices:
        def score(self, request, passages, patience):
            return np.array([float("formatPrice.ts" in passage.splitlines()[0]) for passage in passages])

    question = {"repo": "shop", "todo": "promise deadline price"}
    assert symbols(Finder(FakeEmbedder()).find(**question))[0] != PRICE
    assert symbols(Finder(FakeEmbedder(), LikesPrices()).find(**question))[0] == PRICE


def test_a_busy_reranker_costs_order_not_the_answer(shop):
    class Busy:
        def score(self, request, passages, patience):
            return None

    found = Finder(embedder=FakeEmbedder(), reranker=Busy()).find("shop", "format an amount", names=["formatPrice"])
    assert symbols(found)[0] == PRICE
