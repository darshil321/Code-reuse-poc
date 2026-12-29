"""Several ranked lists become one."""

from collections import defaultdict

from search.ranking.weights import RANK_SMOOTHING, base_signal


def merge(lists, weights, smoothing=RANK_SMOOTHING):
    """Weighted reciprocal rank fusion. lists: {signal: rows, best first}. Returns {row: score}."""
    scores = defaultdict(float)
    for signal, ranked in lists.items():
        weight = weights.get(base_signal(signal), 0)
        if not weight:
            continue
        for position, row in enumerate(ranked, 1):
            scores[row] += weight / (smoothing + position)
    return dict(scores)


def rerank(ranked, relevance, weight, smoothing=RANK_SMOOTHING):
    """Re-order the rows that have a relevance score. ranked: all rows, best first; the rest keep their place."""
    window = len(relevance)
    fused_place = {row: place for place, row in enumerate(ranked[:window], 1)}
    model_place = {row: place for place, row in enumerate(order(relevance), 1)}
    vote = {row: 1 / (smoothing + fused_place[row]) + weight / (smoothing + model_place[row]) for row in fused_place}
    return order(vote) + ranked[window:]


def order(scores):
    """Best first; ties go to the lower row number, so the same question always gets the same answer."""
    return sorted(scores, key=lambda row: (-scores[row], row))
