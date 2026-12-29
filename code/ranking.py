"""Pure scoring: merge ranked lists, weigh in what the graph knows, re-order the head, judge confidence.

Every number here was set on the 76 practice questions (12 real, 64 written for the purpose) before
the 38 test questions were scored. Change one only with tests/benchmark.py, on the practice questions.
"""
import math
from collections import defaultdict

RANK_SMOOTHING = 20
FUSED_DEPTH = 300

# Weight per signal. The agent's own names and draft carry the search; its request alone says little.
WITH_TERMS = {
    "names": 3, "exact_name": 2, "code": 2, "draft_code": 1, "draft_about": 0.5,
    "words": 0.5, "phrase": 0.5, "request_code": 0.5,
}
REQUEST_ONLY = {"request_code": 2, "words": 0.5}

# The reranker re-orders the first `window` results; its vote counts `weight` against 1 for the fused order.
# When many ask at once it can be busy. `patience` is how many seconds to wait for it: with terms it only improves the
# first place a little (37 instead of 35 of 49 on DevX questions), without terms it finds 8 more of 49 in the top 5.
RERANK_WITH_TERMS = {"window": 10, "weight": 0.5, "patience": 0.5}
RERANK_REQUEST_ONLY = {"window": 20, "weight": 2, "patience": 5}

NEAR_WEIGHT = 0.5
USERS_WEIGHT = 0.25

# Signals that fail for the same reason count once when the signals are asked to agree.
FAMILIES = {
    "names": "name", "exact_name": "name", "code": "code", "draft_code": "code", "draft_about": "draft",
    "words": "request", "request_code": "request", "phrase": "phrase",
}
AGREE_DEPTH = 5
RERANK_AGREE_DEPTH = 2
MIN_AGREEING = 3
STRONG_LEAD = 1.5
LIKELY_LEAD = 1.1


def base_signal(signal):
    """phrase_0, phrase_1, ... share one weight and one family."""
    return "phrase" if signal.startswith("phrase_") else signal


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


def nearness(path, file):
    """Share of the edited file's folders that `path` sits under, 0 to 1."""
    folders = file.split("/")[:-1]
    shared = 0
    for mine, theirs in zip(path.split("/"), folders):
        if mine != theirs:
            break
        shared += 1
    return shared / max(1, len(folders))


def prior(row, file):
    """How likely a function is to be the one people reuse, before looking at the request."""
    trust = 1 + USERS_WEIGHT * math.log1p(row["users"]) / 3
    trust += 0.15 * row["exported"] + 0.05 * row["has_test"] + 0.05 * bool(row["doc"])
    reachable = (1 if row["exported"] else 0.7) * (1 if row["users"] else 0.75)
    return trust * reachable * (1 + NEAR_WEIGHT * nearness(row["path"], file))


def order(scores):
    """Best first; ties go to the lower row number, so the same question always gets the same answer."""
    return sorted(scores, key=lambda row: (-scores[row], row))


def rerank(ranked, relevance, weight, smoothing=RANK_SMOOTHING):
    """Re-order the rows that have a relevance score. ranked: all rows, best first; the rest keep their place."""
    window = len(relevance)
    fused_place = {row: place for place, row in enumerate(ranked[:window], 1)}
    model_place = {row: place for place, row in enumerate(order(relevance), 1)}
    vote = {
        row: 1 / (smoothing + fused_place[row]) + weight / (smoothing + model_place[row]) for row in fused_place
    }
    return order(vote) + ranked[window:]


def agreeing(row, lists, relevance):
    """How many independent kinds of evidence put this row near the top."""
    families = {FAMILIES[base_signal(signal)] for signal, ranked in lists.items() if row in ranked[:AGREE_DEPTH]}
    return len(families) + (row in order(relevance)[:RERANK_AGREE_DEPTH])


def confidence(best, scores, lists, relevance, twins=frozenset()):
    """"strong", "likely" or "weak" for the first result.

    twins: rows that are the same answer in another project. They are no rivals of the first result.

    A fixed cut on the reranker's score does not work: it gives a wrong function 0.8 as easily as a
    right one. What separates them is a clear lead over the runner-up with several signals agreeing.
    """
    runner_up = max((score for row, score in scores.items() if row != best and row not in twins), default=0)
    lead = scores[best] / runner_up if runner_up else math.inf
    if agreeing(best, lists, relevance) < MIN_AGREEING or lead < LIKELY_LEAD:
        return "weak"
    return "strong" if lead >= STRONG_LEAD else "likely"
