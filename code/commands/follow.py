"""graph.py follow and unfollow: index what is checked out in the user's own clone, or the shared branch again."""

import os

from commands import models
from commands.add import index
from commands.upkeep.refresh import bring_up_to_date
from projects import git
from projects.discover import project_at
from projects.names import choose
from settings import conf
from settings.locks import run_lock
from settings.register import set_followed


def follow(path):
    """Index what is checked out in this clone from now on. Every sync keeps to that."""
    root = git.ask(path, "rev-parse", "--show-toplevel")
    if root is None:
        raise git.SyncError(f"{path} is not in a git repo with files")
    models.require_models()
    with run_lock():
        name = project_at(root) or next(iter(choose([root], conf.load())))
        index(name, os.path.realpath(root), "HEAD")
        set_followed(name, True)
    print(f"{name} now shows what is checked out in {root}, as soon as it is committed")


def unfollow(name):
    """Back to the main branch that the team shares."""
    root = conf.root(name)
    models.require_models()
    with run_lock():
        set_followed(name, False)
        bring_up_to_date(name, root)
    print(f"{name} shows the shared main branch again")
