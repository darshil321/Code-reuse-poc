"""When the first result is called strong."""

import pytest

from search.ranking.confidence import confidence

AGREED = {"names": [1], "code": [1], "words": [1]}


@pytest.mark.parametrize(
    "scores, lists, expected",
    [
        ({1: 3.0, 2: 1.0}, AGREED, "strong"),
        ({1: 1.2, 2: 1.0}, AGREED, "likely"),
        ({1: 1.05, 2: 1.0}, AGREED, "weak"),
        ({1: 3.0, 2: 1.0}, {"names": [1], "exact_name": [1], "words": [2]}, "weak"),  # one family is not agreement
        ({1: 3.0}, AGREED, "strong"),
    ],
)
def test_confidence(scores, lists, expected):
    assert confidence(1, scores, lists, {}) == expected


def test_a_result_the_reranker_put_first_from_behind_is_not_strong():
    assert confidence(2, {1: 3.0, 2: 1.0}, {"names": [2], "code": [2], "words": [2]}, {2: 0.9}) == "weak"


def test_a_runner_up_with_no_score_does_not_divide_by_zero():
    assert confidence(1, {1: 1.0, 2: 0.0}, AGREED, {}) == "strong"


def test_the_same_function_in_another_project_is_no_rival():
    scores = {1: 3.0, 2: 2.9, 3: 1.0}
    assert confidence(1, scores, AGREED, {}) == "weak"
    assert confidence(1, scores, AGREED, {}, twins={2}) == "strong"
