"""What each signal is worth."""

RANK_SMOOTHING = 20
FUSED_DEPTH = 300
# Weight per signal. The agent's own names and draft carry the search; its request alone says little.
WITH_TERMS = {
    "names": 3,
    "exact_name": 2,
    "code": 2,
    "draft_code": 1,
    "draft_about": 0.5,
    "words": 0.5,
    "phrase": 0.5,
    "request_code": 0.5,
}
REQUEST_ONLY = {"request_code": 2, "words": 0.5}
# The reranker re-orders the first `window` results; its vote counts `weight` against 1 for the fused order.
# When many ask at once it can be busy. `patience` is how many seconds to wait for it: with terms it only improves the
# first place a little (37 instead of 35 of 49 on DevX questions), without terms it finds 8 more of 49 in the top 5.
RERANK_WITH_TERMS = {"window": 10, "weight": 0.5, "patience": 0.5}
RERANK_REQUEST_ONLY = {"window": 20, "weight": 2, "patience": 5}
# Signals that fail for the same reason count once when the signals are asked to agree.
FAMILIES = {
    "names": "name",
    "exact_name": "name",
    "code": "code",
    "draft_code": "code",
    "draft_about": "draft",
    "words": "request",
    "request_code": "request",
    "phrase": "phrase",
}


def base_signal(signal):
    """phrase_0, phrase_1, ... share one weight and one family."""
    return "phrase" if signal.startswith("phrase_") else signal
