"""The same ranked lists as search/signals.py, from the shared index."""

from collections import Counter

from indexed.words.text import name_key, tokens
from search.signals import LIST_LENGTH
from spanner.searching.scoring import by_identifiers, by_words, rarest
from spanner.store.lookups import ABOUT, CODE, IDENTIFIERS, WORDS, ByMeaning, ByName, ByWords


def ranked_lists(index, question, allowed):
    """{signal: ids, best first}"""
    texts = _texts(question)
    lookups = [_words(index.corpus, signal, query) for signal, query in texts.items()]
    lookups += _meanings(index.embedder, question)
    if question.names:
        lookups.append(ByName("exact_name", tuple({name_key(name) for name in question.names} - {""})))
    if question.draft:
        lookups.append(_code(index.corpus, question.draft))
    found = index.look_up(lookups, allowed)
    return {signal: _in_order(index, signal, ids, texts, question.draft) for signal, ids in found.items()}


def _texts(question):
    """{signal: {word: weight}} of everything that is searched by its words."""
    texts = {"words": Counter(tokens(question.request))}
    texts.update({f"phrase_{i}": Counter(tokens(phrase)) for i, phrase in enumerate(question.phrases)})
    if question.names:
        texts["names"] = Counter(word for name in question.names for word in set(tokens(name)))
    return texts


def _words(corpus, signal, query):
    return ByWords(signal, WORDS, rarest(corpus, WORDS, query))


def _code(corpus, code):
    return ByWords("code", IDENTIFIERS, rarest(corpus, IDENTIFIERS, Counter(set(tokens(code)))))


def _meanings(embedder, question):
    request, draft = embedder.embed([question.request, question.draft])
    lookups = [ByMeaning("request_code", CODE, request)]
    if question.draft:
        lookups += [ByMeaning("draft_code", CODE, draft), ByMeaning("draft_about", ABOUT, draft)]
    return lookups


def _in_order(index, signal, ids, texts, draft):
    if signal in texts:
        return _best(by_words(index.corpus, {id_: index.counted(id_) for id_ in ids}, texts[signal]))
    rows = {id_: index.rows[id_] for id_ in ids}
    return _best(by_identifiers(index.corpus, rows, draft)) if signal == "code" else ids


def similar_code(index, code, allowed):
    """Functions that use the same identifiers as a piece of code, best first."""
    found = index.look_up([_code(index.corpus, code)], allowed)["code"]
    return _best(by_identifiers(index.corpus, {id_: index.rows[id_] for id_ in found}, code))


def _best(scores):
    return sorted((id_ for id_ in scores if scores[id_] > 0), key=lambda id_: (-scores[id_], id_))[:LIST_LENGTH]
