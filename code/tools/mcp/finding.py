"""find_existing: search this project and all others at the same time."""

from concurrent.futures import ThreadPoolExecutor

from tools import client
from tools.texts.results import OTHERS_ADVICE, OWN_ADVICE, results

OWN, OTHERS = 5, 3
MOST_LINES = {"strong": 260, "likely": 260, "weak": 100}  # longer code of the first result is not sent unasked


def find_existing(session, question):
    status, own, others = _ask(question)
    parts = [f"IN THIS PROJECT\n{results(own, OWN_ADVICE)}"]
    if status["commits_behind"]:
        parts.append(
            f"NOTE: the index is {status['commits_behind']} commits behind; newer functions are missing from it."
        )
    if status["projects"] > 1:
        elsewhere = results(others, OTHERS_ADVICE, elsewhere=True)
        parts.append(f"IN OTHER PROJECTS (cannot be imported from here)\n{elsewhere}")
        if others and not (own and own[0]["match"] == "strong"):
            parts.append(show_first(session, question["repo"], others[0]))
    return "\n\n".join(parts)


def _ask(question):
    """(status, results of this project, results of the others)"""
    with ThreadPoolExecutor() as at_once:
        asked = [
            at_once.submit(client.call, "status", repo=question["repo"]),
            at_once.submit(client.call, "find", **question, k=OWN),
            at_once.submit(client.call, "find", **question, k=OTHERS, scope="others"),
        ]
        return [each.result() for each in asked]


def show_first(session, repo, first):
    """The code of the best result of another project. Without a clear winner its whole file: the job may need more of it."""
    symbol = first["symbol"].split("#")[0] if first["match"] == "weak" else first["symbol"]
    return session.show(repo, first["project"], symbol, MOST_LINES[first["match"]])
