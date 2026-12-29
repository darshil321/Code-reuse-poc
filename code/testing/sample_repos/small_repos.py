"""Repos with one function, told apart by its name and by their address."""

from settings import conf
from testing.repos import make_repo, run_git

ONE_FUNCTION = "export function {0}() {{\n  return 1;\n}}\n"
SECRET = "git@github.com:acme/secret.git"


def small_repo(root, name, origin=None):
    make_repo(root, {"a.ts": ONE_FUNCTION.format(name)})
    if origin:
        run_git(root, "remote", "add", "origin", origin)
    return root


def shown():
    """The projects whose code people in other projects get to see."""
    return set(conf.load()["roots"]) - conf.private()
