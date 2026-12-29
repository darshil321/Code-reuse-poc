"""How rare a word is in all projects together."""

import json
import math
import zlib

import pytest

from spanner.searching.corpus import Corpus
from spanner.store.lookups import IDENTIFIERS, WORDS


def packed(functions, length, **used_in):
    side = {"functions": functions, "length": length, "used_in": used_in}
    return zlib.compress(json.dumps({WORDS: side, IDENTIFIERS: side}).encode())


COUNTS = {"one": packed(10, 50, price=4, cart=1), "two": packed(30, 90, price=6)}


def test_projects_are_added_replaced_and_taken_out():
    corpus, asked = Corpus(), []

    def words_of(names):
        asked.append(names)
        return {name: COUNTS[name] for name in names}

    corpus.follow({"one": "a", "two": "b"}, words_of)
    assert corpus.rarity(WORDS, "price") == pytest.approx(math.log(1 + 30.5 / 10.5))
    assert corpus.mean_length(WORDS) == pytest.approx(140 / 40)
    corpus.follow({"one": "a", "two": "b"}, words_of)
    assert asked == [["one", "two"]]  # nothing changed, so nothing was asked again
    corpus.follow({"two": "c"}, words_of)
    assert asked[1:] == [["two"]] and corpus.rarity(WORDS, "cart") == 0
    assert corpus.rarity(IDENTIFIERS, "price") == pytest.approx(math.log(1 + 24.5 / 6.5))
