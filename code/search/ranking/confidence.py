"""How sure the first result is."""

import math

from search.ranking.merge import order
from search.ranking.weights import FAMILIES, base_signal

AGREE_DEPTH = 5
RERANK_AGREE_DEPTH = 2
MIN_AGREEING = 3
STRONG_LEAD = 1.5
LIKELY_LEAD = 1.1


def confidence(best, scores, lists, relevance, twins=frozenset()):
    """ "strong", "likely" or "weak" for the first result.

    twins: rows that are the same answer in another project. They are no rivals of the first result.

    A fixed cut on the reranker's score does not work: it gives a wrong function 0.8 as easily as a
    right one. What separates them is a clear lead over the runner-up with several signals agreeing.
    """
    runner_up = max((score for row, score in scores.items() if row != best and row not in twins), default=0)
    lead = scores[best] / runner_up if runner_up else math.inf
    if agreeing(best, lists, relevance) < MIN_AGREEING or lead < LIKELY_LEAD:
        return "weak"
    return "strong" if lead >= STRONG_LEAD else "likely"


def agreeing(row, lists, relevance):
    """How many independent kinds of evidence put this row near the top."""
    families = {FAMILIES[base_signal(signal)] for signal, ranked in lists.items() if row in ranked[:AGREE_DEPTH]}
    return len(families) + (row in order(relevance)[:RERANK_AGREE_DEPTH])
