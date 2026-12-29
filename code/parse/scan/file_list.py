"""Which files of a commit are read."""

import re
import subprocess

from parse.file_kinds import FOREIGN_OR_GENERATED, language_of

SYMLINK = "120000"


def list_files(root, commit):
    """(every file as (path, git id), the ones to parse, how many were left out as generated or foreign)."""
    everything, wanted, left_out, own = [], [], 0, own_vendor(root, commit)
    for mode, path, blob in _files(root, commit):
        everything.append((path, blob))
        if mode == SYMLINK or not language_of(path):
            continue
        if skipped_path(path, own):
            left_out += 1
        else:
            wanted.append((path, blob))
    return everything, wanted, left_out


def _files(root, commit):
    """(mode, path, git id), without what cannot be asked for by name and without other repos, as in a submodule."""
    for line in git(root, "ls-tree", "-r", "-z", commit, check=True).split("\0")[:-1]:
        facts, path = line.split("\t", 1)
        mode, kind, blob = facts.split()
        if kind == "blob" and "\n" not in path and path.isprintable():
            yield mode, path, blob


def own_vendor(root, commit):
    """The folder under vendor/ that belongs to the same organisation as the repo itself, going by its go.mod: k8s.io/kubernetes also owns vendor/k8s.io/."""
    module = re.search(r"^module\s+(\S+)", git(root, "show", f"{commit}:go.mod"), re.M)
    parts = module.group(1).split("/")[:-1] if module else []
    return "vendor/" + "/".join(parts) + "/" if parts and parts != ["github.com"] else None


def skipped_path(path, own):
    return bool(FOREIGN_OR_GENERATED.search(path.removeprefix("vendor/") if own and path.startswith(own) else path))


def git(root, *arguments, check=False):
    done = subprocess.run(
        ["git", "-C", root, *arguments],
        stdout=subprocess.PIPE,
        stderr=None if check else subprocess.DEVNULL,
        check=check,
    )
    return done.stdout.decode("utf8", "surrogateescape")
