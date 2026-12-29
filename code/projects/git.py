"""Ask git and gh, and get an answer or a SyncError in any case."""

import os
import subprocess

from projects import processes


class SyncError(RuntimeError):
    """Something outside this tool (git, gh) did not work."""


def ask(root, *arguments):
    """Output of a git command, or None when it fails."""
    done = run(["git", "-C", root, *arguments])
    return done.stdout.strip() if done.returncode == 0 else None


def run(command, timeout=None):
    """A path or a message that is not valid UTF-8 must not stop the work on other projects, nor a server that never answers."""
    asks_nobody = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"}
    try:
        options = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "errors": "replace",
            "env": asks_nobody,
        }
        return processes.run(command, timeout, **options) if timeout else subprocess.run(command, **options)
    except subprocess.TimeoutExpired as problem:
        raise SyncError(f"{' '.join(command[:4])} ... gave no answer in {timeout} seconds") from problem


def holds(root, commit):
    """Whether a commit is part of this repo."""
    return ask(root, "cat-file", "-e", f"{commit}^{{commit}}") is not None


def main_branch(root):
    """What the team shares, not the branch that happens to be checked out."""
    return "origin/HEAD" if newest(root, "origin/HEAD") else "HEAD"


def newest(root, branch):
    """The commit a branch is at, or None."""
    return ask(root, "rev-parse", "--verify", "-q", f"{branch}^{{commit}}")
