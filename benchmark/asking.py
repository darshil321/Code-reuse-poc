"""Ask the search one question in every way that is scored."""

import time

from right import is_right, rank_of, right_answers

DEPTH = 200  # how far down the list a right answer is still looked for


def answer_question(finder, question, working_in):
    own = _own_function(question)
    answer = {"split": question["split"]}
    for mode, terms in _ways_to_ask(question).items():
        found, seconds = _ask(finder, question["repo"], question, terms, own)
        answer.update(_outcome(mode, found, seconds, question))
        if working_in:
            answer.update(_answer_from_elsewhere(finder, question, working_in, mode, terms, own))
    return answer


def _own_function(question):
    """The function that was written by hand must not be the answer to its own question."""
    name = question.get("hand_written_function")
    return [(question["file"], name)] if name else []


def _ways_to_ask(question):
    terms = question["terms"]
    return {"todo_only": {}, "with_terms": {name: terms[name] for name in ("names", "phrases", "draft")}}


def _answer_from_elsewhere(finder, question, working_in, mode, terms, own):
    elsewhere = {**terms, "scope": "others"}
    hidden = [(question["repo"], *symbol) for symbol in own]
    found, seconds = _ask(finder, working_in, question, elsewhere, hidden)
    without, _ = _ask(finder, working_in, question, elsewhere, hidden + _right_ones(found, question))
    return {
        **_outcome(f"others_{mode}", found, seconds, question),
        f"absent_{mode}_match": without[0]["match"] if without else None,
    }


def _right_ones(found, question):
    """Every spelling of the answer, also the copies of it."""
    right = [hit for hit in found if is_right(hit, right_answers(question))]
    places = [(hit["project"], *hit["symbol"].split("#")) for hit in right]
    return [(project, path, symbol.split(".")[-1]) for project, path, symbol in places]


def _ask(finder, repo, question, terms, hide):
    started = time.time()
    found = finder.find(repo, question["to_do"], file=question["file"], k=DEPTH, hide=hide, **terms)
    return found, round(time.time() - started, 3)


def _outcome(mode, found, seconds, question):
    return {
        mode: rank_of(found, right_answers(question)),
        f"{mode}_seconds": seconds,
        f"{mode}_match": found[0].get("match") if found else None,
        f"{mode}_first": found[0].get("project", "") + ":" + found[0]["symbol"] if found else None,
    }
