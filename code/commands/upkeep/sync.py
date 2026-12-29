"""graph.py sync: index every repo that changed."""

from commands.models import require_models
from commands.upkeep.look import followed_roots, look
from commands.upkeep.mirrors import already_there, newest_mirrors
from commands.upkeep.refresh import bring_up_to_date
from projects.github import left_over
from projects.names import choose
from settings import conf, version
from settings.locks import run_lock
from spanner.address import is_shared


def sync(folder=None, organisation=None, owner=None, seen=None):
    """Returns the problems, one text per project that could not be indexed. The other projects are not held up.

    seen: the answer of look(), when it was asked just before.
    """
    require_models()
    version.look_again()
    with run_lock():
        here, heads = seen or look(folder, organisation)
        settled = already_there(heads or {})
        changed = {repo: commit for repo, commit in (heads or {}).items() if repo not in settled}
        mirrors, problems = newest_mirrors(changed)
        outcomes = _refresh_all([*mirrors, *here], owner, problems)
        if organisation:
            _say_what_is_left_over(organisation, heads)
        problems += _publish()
    up_to_date = outcomes.count(False) + len(settled)
    print(f"{outcomes.count(True)} indexed, {up_to_date} already up to date, {len(problems)} failed", flush=True)
    return problems


def _refresh_all(roots, owner, problems):
    """For each project whether it had to be indexed. Adds what went wrong to `problems`."""
    outcomes = []
    for name, root in {**choose(roots, conf.load(), owner), **followed_roots()}.items():
        try:
            outcomes.append(bring_up_to_date(name, root))
        except Exception as problem:  # whatever is wrong with one repo is reported, and the next one gets its turn
            problems.append(f"{name}: {problem}")
    return outcomes


def _publish():
    """Bring the shared index up to date too, where there is one."""
    if not is_shared():
        return []
    from spanner.connection import publish_all

    try:
        return publish_all()
    except Exception as problem:  # the index on this machine is ready all the same; the next run sends what is missing
        return [f"the shared index: {problem}"]


def _say_what_is_left_over(organisation, heads):
    for name in left_over(organisation, heads, conf.load()):
        advice = f"To stop finding its old code: python3 graph.py remove {name}"
        print(f"{name}: its repo is not in {organisation} any more. {advice}")
