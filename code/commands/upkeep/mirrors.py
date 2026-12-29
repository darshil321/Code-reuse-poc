"""The copies of GitHub repos that have to be fetched."""

from concurrent.futures import ThreadPoolExecutor

from indexed.state import indexed_commit
from meaning.specs import EMBEDDER
from projects import git, mirror
from settings import conf

FETCHES_AT_ONCE = 8


def already_there(heads):
    """The repos of {owner/name: newest commit} whose index is at that commit. Asks neither git nor GitHub, so hundreds cost nothing."""
    config = conf.load()
    names = {root: name for name, root in config["roots"].items() if name in config["preload"]}

    def is_there(repo, commit):
        name = names.get(mirror.mirror_folder(repo))
        return name is not None and mirror.is_there(repo) and commit == indexed_commit(name, EMBEDDER.name)

    return {repo for repo, commit in heads.items() if is_there(repo, commit)}


def newest_mirrors(heads):
    """(folders, problems) for the repos in {owner/name: newest commit}, fetched several at a time."""

    def fetch(repo):
        try:
            return mirror.mirror(repo, heads[repo]), None
        except (git.SyncError, OSError) as problem:
            return None, str(problem)

    with ThreadPoolExecutor(FETCHES_AT_ONCE) as pool:
        fetched = list(pool.map(fetch, heads))
    return [root for root, _ in fetched if root], [problem for _, problem in fetched if problem]
