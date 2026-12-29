from collections import Counter

import numpy as np
import pytest
from bm25 import BM25, count_words
from text import name_key, tokens, words


@pytest.mark.parametrize("name, expected", [
    ("getHTTPStatus", "get HTTP Status"), ("snake_case_2", "snake case 2"), ("", ""), (None, ""),
])
def test_words(name, expected):
    assert words(name) == expected


def test_a_name_and_a_sentence_share_tokens():
    assert set(tokens("loadTokens")) == set(tokens("loading the token"))


def test_stop_words_and_single_letters_are_dropped():
    assert tokens("return the x of a function") == []


def test_a_name_key_joins_spellings_but_not_opposites():
    assert name_key("getHTTPStatus") == name_key("get_http_status") == name_key("GetHttpStatus")
    assert len({name_key(name) for name in ("isEmpty", "isNotEmpty", "empty", "toString", "isString")}) == 5


def test_bm25_prefers_the_rare_word_and_ignores_unknown_ones():
    index = BM25(count_words([{"get": 1, "price": 1}, {"get": 1, "user": 1}, {"get": 1, "team": 1}]))
    scores = index.score(Counter(["get", "price", "unheard"]))
    assert int(np.argmax(scores)) == 0
    assert index.score({"unheard": 1}).sum() == 0


def test_bm25_on_an_empty_index():
    assert len(BM25(count_words([])).score({"a": 1})) == 0
