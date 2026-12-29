"""The code itself. It is never stored in Spanner: it is read from git, by whoever may read the repo there."""

import os

from indexed.source import Source
from projects import git
from projects.mirror import mirror, mirror_folder
from settings import conf
from settings.locks import run_lock

GITHUB = "github.com/"


def source_of(origin, commit):
    """The files of a repo at a commit, from a copy that is made or brought up to date for it."""
    if not origin.startswith(GITHUB):
        raise git.SyncError(f"the code of {origin} is not on this machine: index a clone of it with graph.py add")
    with run_lock():  # one at a time, also when graph.py sync runs beside the server
        root = mirror(origin.removeprefix(GITHUB))
    if not git.holds(root, commit):
        raise git.SyncError(f"{origin} has no commit {commit} any more: publish it again")
    return Source(root, commit)


def root_at_hand(origin, commit):
    """A folder on this machine that has the commit, or None."""
    return next((root for root in _known_roots(origin) if os.path.isdir(root) and git.holds(root, commit)), None)


def _known_roots(origin):
    config = conf.load()
    yield from (config["roots"][name] for name, known in config.get("origins", {}).items() if known == origin)
    if origin.startswith(GITHUB):
        yield mirror_folder(origin.removeprefix(GITHUB))
