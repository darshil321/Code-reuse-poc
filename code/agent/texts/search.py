"""Search results for find_existing.py and todo.py."""

from agent import client

SHOWN_FROM_OTHERS = 3
ELSEWHERE = (
    "IN OTHER PROJECTS. These cannot be imported from here. If nothing above fits and one of these does, "
    "copy it and say where it came from, or suggest moving it to a shared package."
)
ADVICE = {
    "strong": "MATCH: strong. The first result leads clearly and several signals agree. Read it with show; reuse it unless it cannot do the job.",
    "likely": "MATCH: likely. The first result is ahead, not by much. Read the first three before deciding.",
    "weak": "MATCH: weak. No clear winner: either several similar functions exist or none does. Read the first five. If none fits, ask again with other generic names, general phrases and a draft before writing new code.",
}
ADVICE_ELSEWHERE = {
    "strong": "MATCH: strong. The first one very likely does this job.",
    "likely": "MATCH: likely. The first one may do this job. Read it before deciding.",
    "weak": "MATCH: weak. No clear winner: either several of these do nearly the same, or none does this job. Go by name and signature, and read before copying.",
}


def find_everywhere(repo, **question):
    """Search this project and all others, and format both, with a warning when the index is behind the repo."""
    status = client.call("status", repo=repo)
    here = show(client.call("find", repo=repo, **question), status)
    elsewhere = find_elsewhere(repo, **question) if status["projects"] > 1 else ""
    return f"IN THIS PROJECT\n{here}\n\n{elsewhere}" if elsewhere else here


def find_elsewhere(repo, **question):
    """What other projects have, as text; empty when this is the only project."""
    found = client.call("find", repo=repo, **{**question, "scope": "others", "k": SHOWN_FROM_OTHERS})
    return f"{ELSEWHERE}\n{show(found, with_project=True)}" if found else ""


def show(results, status=None, with_project=False):
    if not results:
        return "nothing found"
    notes = [(ADVICE_ELSEWHERE if with_project else ADVICE)[results[0]["match"]]]
    if status and status["commits_behind"]:
        notes.append(
            f"NOTE: the index is {status['commits_behind']} commits behind; newer functions are missing from it."
        )
    return "\n".join([*notes, *(show_one(place, result, with_project) for place, result in enumerate(results, 1))])


def show_one(place, result, with_project=False):
    project = f"[{result['project']}] " if with_project else ""
    doc = f"doc: {result['doc'].splitlines()[0]}" if result["doc"] else "no doc comment"
    facts = ", ".join(
        [
            "exported" if result["exported"] else "NOT exported",
            f"used in {result['used_by_files']} files",
            f"tests: {'yes' if result['has_test'] else 'not seen'}",
            f"package {result['package']}",
        ]
    )
    return "\n".join(
        [
            f"{place}. {project}{result['symbol']} (line {result['line']})",
            f"   {result['signature']}",
            f"   {doc}",
            f"   {facts}; example: {result['example_call']}",
        ]
    )
