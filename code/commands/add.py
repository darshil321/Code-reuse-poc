"""graph.py add: index one repo and make it searchable."""

import os
import re
import sys

from commands import build, models
from projects import git
from projects.origin import origin
from settings import conf
from settings.locks import run_lock
from settings.register import entry, privacy, register

REPO_NAME = re.compile(r"[\w][\w.-]*")


def add(path, name=None):
    root = os.path.realpath(path)
    chosen, name = bool(name), name or os.path.basename(root)
    models.require_models()
    with run_lock():
        check_name(name, root, chosen)
        try:
            index(name, root, "HEAD")
        except git.SyncError as problem:
            sys.exit(str(problem))
    print("indexed", name, "- a running server.py picks it up by itself")


def check_name(name, root, chosen):
    if not REPO_NAME.fullmatch(name):
        sys.exit(f"{name!r} cannot be used as a name: letters, digits, dot, dash and underscore only")
    roots = conf.load()["roots"]
    if roots.get(name) not in (None, root) and not chosen:
        sys.exit(f"{name} already stands for {roots[name]}: pass --name to replace it or to pick another name")
    alike = [other for other in roots if other != name and other.casefold() == name.casefold()]
    if alike:  # on many disks both would be the same file
        sys.exit(f"{name} differs from {alike[0]} only in upper and lower case: pass --name to pick another name")


def index(name, root, branch):
    """Index `branch` of the repo at `root`. When that fails, whatever was there before stays in use."""
    commit = git.newest(root, branch)
    if commit is None:
        raise git.SyncError(f"{root} is not a git repo with a commit")
    wanted, old = {"root": root, "branch": branch, "source": origin(root)}, entry(name)
    before = privacy(conf.load())
    register(
        name, ready=old["ready"] and old["root"] == root, **wanted
    )  # private from here on, before it can be searched
    try:
        build.build(name, commit)
    except BaseException:
        register(name, **old, back_to=before)
        raise
    register(name, ready=True, **wanted)
