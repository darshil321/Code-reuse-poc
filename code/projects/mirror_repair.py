"""Copies that were left damaged or locked by a git that was killed."""

import itertools
import os
import shutil

from projects import git

MIRROR_MARK = "codegraph.mirror"


def clear_ruins(root):
    """Of a copy that is damaged so badly that git does not know it any more. Only if this tool made it."""
    if not os.path.isdir(root) or git.run(["git", "--git-dir", root, "rev-parse", "--git-dir"]).returncode == 0:
        return
    marked = (
        git.run(["git", "config", "--file", os.path.join(root, "config"), "--get", MIRROR_MARK]).stdout.strip()
        == "true"
    )
    if os.listdir(root) and not marked:
        raise git.SyncError(
            f"{root} is not a git repo, and nothing shows that this tool made it. Move it away to get a new copy."
        )
    shutil.rmtree(root)


def remove_old_locks(root):
    """Of a copy that only this tool writes to, one process at a time: a lock is left from a git that was killed."""
    for here, _, files in itertools.chain([(root, [], os.listdir(root))], os.walk(os.path.join(root, "refs"))):
        for file in files:
            if file.endswith(".lock"):
                os.remove(os.path.join(here, file))
