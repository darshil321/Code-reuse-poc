"""Bare copies of GitHub repos that only this tool writes to, under CODE_GRAPH_HOME/repos."""

import os
import shutil

from projects import git
from projects.mirror_repair import MIRROR_MARK, clear_ruins, remove_old_locks
from settings import conf

LOGIN = "credential.https://github.com.helper"
WITH_LOGIN = ("-c", f"{LOGIN}=", "-c", f"{LOGIN}=!gh auth git-credential")  # what `gh auth setup-git` would write


COPY_TIMEOUT = 1800


# Git would clean up in the background, after we let go of the lock. We do it ourselves, going by the number of packs, so
# every fetch has to leave one: by default a small fetch leaves many single files instead.
NO_CLEANING = ("-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "fetch.unpackLimit=1")
MANY_PACKS = 50


def mirror(repo, commit=None):
    """A bare clone of the main branch, brought up to date. Returns its folder.

    commit: where that branch is now, if known. Nothing is fetched when the copy is there already.
    """
    root = mirror_folder(repo)
    clear_ruins(root)
    if commit and os.path.isdir(root) and git.newest(root, "HEAD") == commit:
        return root
    done = _fetch(root) if os.path.isdir(root) else _clone(repo, root)
    if done.returncode:
        raise git.SyncError(f"{repo}: {done.stderr.strip()}")
    return root


def _fetch(root):
    branch = git.ask(root, "symbolic-ref", "HEAD")
    remove_old_locks(root)
    fetch = ["git", "-C", root, *WITH_LOGIN, *NO_CLEANING, "fetch", "-q", "origin", f"+HEAD:{branch}"]
    done = git.run(fetch, COPY_TIMEOUT)
    packs = [file for file in os.listdir(os.path.join(root, "objects/pack")) if file.endswith(".pack")]
    if done.returncode == 0 and len(packs) > MANY_PACKS:
        git.run(["git", "-C", root, "gc", "-q"], COPY_TIMEOUT)
    return done


def _clone(repo, root):
    unfinished = root + ".part"
    shutil.rmtree(unfinished, ignore_errors=True)
    os.makedirs(os.path.dirname(root), exist_ok=True)
    done = git.run(["gh", "repo", "clone", repo, unfinished, "--", "--bare", "--single-branch", "-q"], COPY_TIMEOUT)
    if done.returncode == 0:
        git.ask(unfinished, "config", MIRROR_MARK, "true")
        os.replace(unfinished, root)
    return done


def mirror_folder(repo):
    return os.path.join(mirrors(), f"{repo}.git")


def mirrors():
    return os.path.join(conf.DATA, "repos")


def is_there(repo):
    """Whether a copy exists, as far as one look at the disk can tell."""
    return os.path.isfile(os.path.join(mirror_folder(repo), "HEAD"))


def is_mirror(root):
    """Whether mirror() made it. A clone of somebody else can lie in the same folder."""
    return git.ask(root, "config", "--local", "--get", MIRROR_MARK) == "true"
