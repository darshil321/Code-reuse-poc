import pytest
import ranking

ROW = {"users": 0, "exported": 1, "has_test": 0, "doc": "", "path": "src/a/b.ts"}


def test_merge_adds_weighted_votes_and_ignores_unknown_signals():
    scores = ranking.merge({"names": [7, 8], "words": [8], "mystery": [9]}, ranking.WITH_TERMS)
    assert scores[7] == pytest.approx(3 / 21)
    assert scores[8] == pytest.approx(3 / 22 + 0.5 / 21)
    assert 9 not in scores


def test_every_phrase_uses_the_phrase_weight():
    scores = ranking.merge({"phrase_0": [1], "phrase_12": [1]}, ranking.WITH_TERMS)
    assert scores[1] == pytest.approx(2 * 0.5 / 21)


def test_every_weighted_signal_belongs_to_a_family():
    assert set(ranking.WITH_TERMS) | set(ranking.REQUEST_ONLY) <= set(ranking.FAMILIES)


@pytest.mark.parametrize("path, file, expected", [
    ("src/a/b.ts", "src/a/c.ts", 1), ("src/x/b.ts", "src/a/c.ts", 0.5), ("lib/b.ts", "src/a/c.ts", 0), ("lib/b.ts", "", 0),
])
def test_nearness(path, file, expected):
    assert ranking.nearness(path, file) == expected


def test_prior_prefers_used_exported_and_near():
    plain = ranking.prior(ROW, "other/x.ts")
    assert ranking.prior({**ROW, "users": 5}, "other/x.ts") > plain
    assert ranking.prior({**ROW, "exported": 0}, "other/x.ts") < plain
    assert ranking.prior(ROW, "src/a/x.ts") > plain


def test_order_breaks_ties_the_same_way_every_time():
    assert ranking.order({3: 1.0, 1: 1.0, 2: 2.0}) == [2, 1, 3]


def test_rerank_moves_only_the_scored_head():
    assert ranking.rerank([1, 2, 3, 4], {1: 0.1, 2: 0.9}, weight=5) == [2, 1, 3, 4]
    assert ranking.rerank([1, 2, 3], {1: 0.1, 2: 0.9}, weight=0) == [1, 2, 3]


AGREED = {"names": [1], "code": [1], "words": [1]}


@pytest.mark.parametrize("scores, lists, expected", [
    ({1: 3.0, 2: 1.0}, AGREED, "strong"),
    ({1: 1.2, 2: 1.0}, AGREED, "likely"),
    ({1: 1.05, 2: 1.0}, AGREED, "weak"),
    ({1: 3.0, 2: 1.0}, {"names": [1], "exact_name": [1], "words": [2]}, "weak"),  # one family is not agreement
    ({1: 3.0}, AGREED, "strong"),
])
def test_confidence(scores, lists, expected):
    assert ranking.confidence(1, scores, lists, {}) == expected


def test_a_result_the_reranker_put_first_from_behind_is_not_strong():
    assert ranking.confidence(2, {1: 3.0, 2: 1.0}, {"names": [2], "code": [2], "words": [2]}, {2: 0.9}) == "weak"


def test_a_runner_up_with_no_score_does_not_divide_by_zero():
    assert ranking.confidence(1, {1: 1.0, 2: 0.0}, AGREED, {}) == "strong"


def test_the_same_function_in_another_project_is_no_rival():
    scores = {1: 3.0, 2: 2.9, 3: 1.0}
    assert ranking.confidence(1, scores, AGREED, {}) == "weak"
    assert ranking.confidence(1, scores, AGREED, {}, twins={2}) == "strong"
