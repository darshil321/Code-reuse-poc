"""What the repos are at now, without fetching anything."""

from projects import git, github
from projects.discover import repos_under
from settings import conf


def look(folder=None, organisation=None):
    """What the repos are at now. Cheap: nothing is fetched."""
    roots = [*(repos_under(folder) if folder else ()), *followed_roots().values()]
    here = {root: (git.newest(root, "HEAD"), git.newest(root, "origin/HEAD")) for root in roots}
    return here, github.github_heads(organisation) if organisation else None


def followed_roots():
    """{name: folder} of the clones their users follow. They count wherever they are."""
    return {name: conf.root(name) for name in sorted(conf.followed())}
