"""Bring one project up to date."""

from commands.add import index
from indexed.state import indexed_commit
from meaning.specs import EMBEDDER
from projects import git
from projects.origin import origin
from settings import conf
from settings.register import entry, register


def bring_up_to_date(name, root):
    """Index the shared main branch of a project, or what its user follows, unless that is what is indexed. Returns whether it had to."""
    branch = "HEAD" if name in conf.followed() else git.main_branch(root)
    newest = git.newest(root, branch)
    if newest is None or name not in conf.load()["roots"] or newest != indexed_commit(name, EMBEDDER.name):
        index(name, root, branch)
        return True
    wanted = {"root": root, "ready": True, "branch": branch, "source": origin(root)}
    if entry(name) != wanted:
        register(name, **wanted)
    return False
