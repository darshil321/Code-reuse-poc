"""From names and sentences to words."""

import pytest

from indexed.words.text import name_key, tokens, words


@pytest.mark.parametrize(
    "name, expected", [("getHTTPStatus", "get HTTP Status"), ("snake_case_2", "snake case 2"), ("", ""), (None, "")]
)
def test_words(name, expected):
    assert words(name) == expected


def test_a_name_and_a_sentence_share_tokens():
    assert set(tokens("loadTokens")) == set(tokens("loading the token"))


def test_stop_words_and_single_letters_are_dropped():
    assert tokens("return the x of a function") == []


def test_a_name_key_joins_spellings_but_not_opposites():
    assert name_key("getHTTPStatus") == name_key("get_http_status") == name_key("GetHttpStatus")
    assert len({name_key(name) for name in ("isEmpty", "isNotEmpty", "empty", "toString", "isString")}) == 5
