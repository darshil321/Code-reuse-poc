"""The ranked list that each signal gives for one question. search/ranking/weights.py holds what each is worth."""

from collections import Counter, namedtuple

import numpy as np

from indexed.words.text import name_key, tokens

LIST_LENGTH = 200
EXACT_NAME_LENGTH = 50


Question = namedtuple("Question", "request names phrases draft", defaults=((), (), ""))


def ranked_lists(index, question, allowed):
    """{signal: rows, best first}. allowed: which rows may be returned."""
    request_vector, draft_vector = index.embedder.embed([question.request, question.draft])
    return {
        "words": _by_words(index, question.request, allowed),
        "request_code": _top(index.code @ request_vector, allowed),
        **{f"phrase_{i}": _by_words(index, phrase, allowed) for i, phrase in enumerate(question.phrases)},
        **(_by_names(index, question.names, allowed) if question.names else {}),
        **(_by_draft(index, question.draft, draft_vector, allowed) if question.draft else {}),
    }


def _by_words(index, text, allowed):
    return _top(index.by_field.score(Counter(tokens(text))), allowed)


def _by_names(index, names, allowed):
    wanted = Counter(word for name in names for word in set(tokens(name)))
    hits = {i for name in names for i in index.by_name.get(name_key(name), ()) if allowed[i]}
    exact = sorted(hits, key=lambda i: (-index.rows[i]["users"] * (1 + index.rows[i]["exported"]), i))
    return {"names": _top(index.by_field.score(wanted), allowed), "exact_name": exact[:EXACT_NAME_LENGTH]}


def _by_draft(index, draft, vector, allowed):
    return {
        "code": by_code(index, draft, allowed),
        "draft_code": _top(index.code @ vector, allowed),
        "draft_about": _top(index.about @ vector, allowed),
    }


def by_code(index, code, allowed):
    """Functions that use the same identifiers as a piece of code."""
    return _top(index.by_identifier.score(Counter(set(tokens(code)))) / index.size_penalty, allowed)


def _top(scores, allowed, count=LIST_LENGTH):
    """The best rows that may be returned and have a score at all; ties go to the lower row number."""
    scores = np.where(allowed, scores, -np.inf)
    count = min(count, len(scores))
    if not count:
        return []
    head = np.argpartition(-scores, count - 1)[:count]
    head = head[np.lexsort((head, -scores[head]))]
    return [int(i) for i in head if scores[i] > 0]
