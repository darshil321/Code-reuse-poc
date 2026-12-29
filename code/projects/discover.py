"""Find the git repos on this machine, and the project that a folder belongs to."""

import os

from projects import git
from projects.origin import origin
from settings import conf

MAX_DEPTH = 4
SKIPPED_FOLDERS = frozenset(("node_modules", "vendor", "dist", "build", "target", "venv"))


def repos_under(folder):
    """Every git repo below `folder`, also one inside another. A second checkout of a repo has a .git file and is skipped."""
    top = os.path.realpath(folder)
    for here, folders, _ in os.walk(top):
        depth = 0 if here == top else os.path.relpath(here, top).count(os.sep) + 1
        if os.path.isdir(os.path.join(here, ".git")):
            yield here
        folders[:] = sorted(
            name for name in folders if depth < MAX_DEPTH and name not in SKIPPED_FOLDERS and not name.startswith(".")
        )


def checkout(name, folder):
    """Where the files of a project can be edited: its own folder, or the clone around `folder` when a mirror is indexed."""
    root = conf.root(name)
    if git.ask(root, "rev-parse", "--is-inside-work-tree") == "true":
        return root
    return git.ask(folder, "rev-parse", "--show-toplevel") if project_at(folder) == name else None


def project_at(folder):
    """The name under which the repo around `folder` is indexed, or None."""
    root = git.ask(folder, "rev-parse", "--show-toplevel")
    if root is None:
        return None
    config, source = conf.load(), origin(root)
    same = [name for name, known in config.get("origins", {}).items() if known == source]
    at_this_place = [name for name in same if os.path.realpath(config["roots"][name]) == os.path.realpath(root)]
    return next(iter(at_this_place or same), None)
