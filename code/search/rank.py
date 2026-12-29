"""Put the functions that fit a question in order, and say how sure the first one is."""

from indexed.words.text import words
from search.ranking.confidence import confidence
from search.ranking.merge import merge, order, rerank
from search.ranking.prior import prior
from search.ranking.weights import FUSED_DEPTH, REQUEST_ONLY, RERANK_REQUEST_ONLY, RERANK_WITH_TERMS, WITH_TERMS

PASSAGE_FIELD_CHARS = 300
PASSAGE_CODE_CHARS = 900


def rank(index, reranker, question, file, allowed):
    """(rows best first, confidence in the first one). file: the one being edited."""
    with_terms = bool(question.names or question.phrases or question.draft)
    setting = RERANK_WITH_TERMS if with_terms else RERANK_REQUEST_ONLY
    lists = index.ranked_lists(question, allowed)
    merged = merge(lists, WITH_TERMS if with_terms else REQUEST_ONLY)
    scores = {i: merged[i] * prior(index.rows[i], file) for i in order(merged)[:FUSED_DEPTH]}
    if not scores:
        return [], None
    ranked = order(scores)
    relevance = _relevance(index, reranker, question, ranked[: setting["window"]], setting["patience"])
    if relevance:
        ranked = rerank(ranked, relevance, setting["weight"])
    return ranked, confidence(ranked[0], scores, lists, relevance, index.twins(ranked[0]))


def _relevance(index, reranker, question, rows, patience):
    """{row: how well it fits, as the reranker sees it}, or {} when there is none or it is busy."""
    if reranker is None:
        return {}
    scores = reranker.score(_described(question), [_passage(index, index.rows[i]) for i in rows], patience)
    return {} if scores is None else dict(zip(rows, map(float, scores)))


def _described(question):
    if not question.names and not question.phrases:
        return question.request
    return ". ".join([" ".join(words(name) for name in question.names), *question.phrases])


def _passage(index, row):
    source = index.projects[row["project"]].at_hand
    code = source.code(row, limit=PASSAGE_CODE_CHARS)[:PASSAGE_CODE_CHARS] if source else ""
    return f"{row['path']}\n{row['signature'][:PASSAGE_FIELD_CHARS]}\n{row['doc'][:PASSAGE_FIELD_CHARS]}\n{code}"
