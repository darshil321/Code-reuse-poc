"""Talk to server.py, and print what it finds the way an agent should read it."""
import json
import urllib.error
import urllib.request

import conf

PORT = conf.port()
TIMEOUT = 300
ADVICE_ELSEWHERE = {
    "strong": "MATCH: strong. The first one very likely does this job.",
    "likely": "MATCH: likely. The first one may do this job. Read it before deciding.",
    "weak": "MATCH: weak. No clear winner: either several of these do nearly the same, or none does this job. Go by name and signature, and read before copying.",
}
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


class ServerError(RuntimeError):
    """The server could not be reached or refused the question."""


def call(fn, **question):
    # localhost must not go through a company proxy
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = json.dumps({**question, "fn": fn}).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}/", body, {"content-type": "application/json"})
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            return json.load(response)
    except urllib.error.HTTPError as problem:
        raise ServerError(json.load(problem).get("error", str(problem))) from problem
    except urllib.error.URLError as problem:
        raise ServerError(f"no answer on port {PORT}, is server.py running? ({problem.reason})") from problem


def show_one(place, result, with_project=False):
    doc = f"doc: {result['doc'].splitlines()[0]}" if result["doc"] else "no doc comment"
    facts = ", ".join([
        "exported" if result["exported"] else "NOT exported",
        f"used in {result['used_by_files']} files",
        f"tests: {'yes' if result['has_test'] else 'not seen'}",
        f"package {result['package']}",
    ])
    return (
        f"{place}. {'[' + result['project'] + '] ' if with_project else ''}{result['symbol']} (line {result['line']})\n   {result['signature']}\n   {doc}\n"
        f"   {facts}; example: {result['example_call']}"
    )


def show(results, status=None, with_project=False):
    if not results:
        return "nothing found"
    notes = [(ADVICE_ELSEWHERE if with_project else ADVICE)[results[0]["match"]]]
    if status and status["commits_behind"]:
        notes.append(f"NOTE: the index is {status['commits_behind']} commits behind; newer functions are missing from it.")
    return "\n".join([*notes, *(show_one(place, result, with_project) for place, result in enumerate(results, 1))])


def find_elsewhere(repo, **question):
    """What other projects have, as text; empty when this is the only project."""
    found = call("find", repo=repo, **{**question, "scope": "others", "k": SHOWN_FROM_OTHERS})
    return f"{ELSEWHERE}\n{show(found, with_project=True)}" if found else ""


def find(repo, **question):
    """Search this project and all others, and format both, with a warning when the index is behind the repo."""
    status = call("status", repo=repo)
    here = show(call("find", repo=repo, **question), status)
    elsewhere = find_elsewhere(repo, **question) if status["projects"] > 1 else ""
    return f"IN THIS PROJECT\n{here}\n\n{elsewhere}" if elsewhere else here
