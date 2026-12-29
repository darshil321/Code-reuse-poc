"""Keep many projects indexed: find the git repos under a folder or in a GitHub organisation, and index what changed."""
import itertools
import json
import os
import re
import shutil
import subprocess
from functools import lru_cache

import conf
import processes

MAX_DEPTH = 4
SKIPPED_FOLDERS = frozenset(("node_modules", "vendor", "dist", "build", "target", "venv"))
NEWEST_COMMITS = """
query($owner: String!, $endCursor: String) {
  repositoryOwner(login: $owner) {
    repositories(first: 100, after: $endCursor, ownerAffiliations: OWNER, isArchived: false) {
      nodes { nameWithOwner defaultBranchRef { target { oid } } }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""
LOGIN = "credential.https://github.com.helper"
WITH_LOGIN = ("-c", f"{LOGIN}=", "-c", f"{LOGIN}=!gh auth git-credential")  # what `gh auth setup-git` would write
LIST_TIMEOUT, COPY_TIMEOUT = 60, 1800
# Git would clean up in the background, after we let go of the lock. We do it ourselves, going by the number of packs, so
# every fetch has to leave one: by default a small fetch leaves many single files instead.
NO_CLEANING = ("-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "fetch.unpackLimit=1")
MANY_PACKS = 50
LOCAL = "local:"
MIRROR_MARK = "codegraph.mirror"


class SyncError(RuntimeError):
    """Something outside this tool (git, gh) did not work."""


def run(command, timeout=None):
    """A path or a message that is not valid UTF-8 must not stop the work on other projects, nor a server that never answers."""
    asks_nobody = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"}
    try:
        options = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True, "errors": "replace", "env": asks_nobody}
        return processes.run(command, timeout, **options) if timeout else subprocess.run(command, **options)
    except subprocess.TimeoutExpired as problem:
        raise SyncError(f"{' '.join(command[:4])} ... gave no answer in {timeout} seconds") from problem


def git(root, *arguments):
    """Output of a git command, or None when it fails."""
    done = run(["git", "-C", root, *arguments])
    return done.stdout.strip() if done.returncode == 0 else None


def origin(root, hops=5):
    """Which repository this is, whatever the form of its address: `host/owner/name`, or `local:/folder` when it has none."""
    address = git(root, "remote", "get-url", "origin") if hops else None
    if not address:
        return LOCAL + os.path.realpath(root)
    folder = os.path.join(root, address.removeprefix("file://"))
    if os.path.isdir(folder):
        return origin(folder, hops - 1)
    over_ssh = not re.match(r"(?!ssh)\w+://", address)
    plain = re.sub(r"^\w+://", "", re.sub(r"(\.git)?/*$", "", address))
    plain = re.sub(r"^[^/@]*@", "", plain)  # user or token
    host, _, path = plain.partition("/")
    if not host:
        return LOCAL + os.path.realpath(folder)
    if ":" in host:  # git@host:owner/name, or host:port/owner/name
        host, _, first = host.partition(":")
        path = path if first.isdigit() else f"{first}/{path}" if path else first
    return f"{real_host(host) if over_ssh else host}/{path.lstrip('/')}".lower()


@lru_cache(maxsize=None)
def real_host(host):
    """The server behind a name in ~/.ssh/config: people with two accounts use such names. Asks no server."""
    try:
        settings = run(["ssh", "-G", host]).stdout if re.fullmatch(r"\w[\w.-]*", host) else ""
    except OSError:
        settings = ""
    found = re.search(r"^hostname (\S+)$", settings, re.M)
    return re.sub(r"^ssh\.(?=github\.com$)", "", found.group(1) if found else host)


def newest(root, branch):
    """The commit a branch is at, or None."""
    return git(root, "rev-parse", "--verify", "-q", f"{branch}^{{commit}}")


def holds(root, commit):
    """Whether a commit is part of this repo."""
    return git(root, "cat-file", "-e", f"{commit}^{{commit}}") is not None


def main_branch(root):
    """What the team shares, not the branch that happens to be checked out."""
    return "origin/HEAD" if newest(root, "origin/HEAD") else "HEAD"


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


def is_mirror(root):
    """Whether mirror() made it. A clone of somebody else can lie in the same folder."""
    return git(root, "config", "--local", "--get", MIRROR_MARK) == "true"


def mirrors():
    return os.path.join(conf.DATA, "repos")


def free_name(source, taken):
    """A name nobody has yet: the repo's own, else with its owner in front, else with a number. Case does not tell two apart."""
    parts = source.split("/")
    plain, with_owner = (re.sub(r"[^\w.-]", "-", name).lstrip(".-") or "repo" for name in (parts[-1], "-".join(parts[-2:])))
    numbered = (f"{with_owner}-{number}" for number in itertools.count(2))
    return next(name for name in itertools.chain((plain, with_owner), numbered) if name.casefold() not in taken)


def belongs_to(owner, source):
    return not source.startswith(LOCAL) and f"/{owner.lower()}/" in source


def choose(roots, config, owner=None):
    """{name: root} for the repos to index, of `owner` only if given.

    A known project keeps its name. It is recognised by where it was cloned from, then by its folder, so a second clone
    never becomes a second project. Of a clone and a mirror the mirror is used, because sync keeps it up to date.
    """
    by_origin = {source: name for name, source in config.get("origins", {}).items()}
    by_root = {os.path.realpath(root): name for name, root in config["roots"].items()}
    sources = {}
    for root in roots:
        sources.setdefault(origin(root), root)
    wanted = {source: root for source, root in sources.items() if owner is None or belongs_to(owner, source)}
    taken, chosen = {name.casefold() for name in config["roots"]}, {}
    for source, root in sorted(wanted.items(), key=lambda item: item[0] not in by_origin):
        name = by_origin.get(source) or by_root.get(os.path.realpath(root))
        if name is None or name in chosen:  # the folder now holds another repo than the one that had the name
            name = free_name(source, taken)
        taken = taken | {name.casefold()}
        known = config["roots"].get(name)
        keep = known and origin(known) == source and (is_mirror(known) or not is_mirror(root))
        chosen[name] = known if keep else root
    return chosen


def documents(text):
    """The JSON values in a text that has one after the other: `gh --paginate` prints one per page."""
    decoder, place = json.JSONDecoder(), 0
    while text[place:].strip():
        place += len(text[place:]) - len(text[place:].lstrip())
        value, place = decoder.raw_decode(text, place)
        yield value


def github_heads(organisation):
    """{owner/name: newest commit} for every repo of an organisation that the logged-in user may read and that is not
    archived or empty. One question per 100 repos, so it can be asked every minute."""
    question = ["gh", "api", "graphql", "--paginate", "-f", f"owner={organisation}", "-f", f"query={NEWEST_COMMITS}"]
    try:
        done = run(question, LIST_TIMEOUT)
    except FileNotFoundError as problem:
        raise SyncError("the GitHub command line tool `gh` is not installed") from problem
    if done.returncode:
        raise SyncError(f"gh could not list {organisation}: {done.stderr.strip()}")
    try:
        owners = [page["data"]["repositoryOwner"] for page in documents(done.stdout)]
        if None in owners:
            raise SyncError(f"there is no {organisation} on GitHub, or your login may not see it")
        repos = [repo for owner in owners for repo in owner["repositories"]["nodes"] if repo and repo["defaultBranchRef"]]
        return {repo["nameWithOwner"]: repo["defaultBranchRef"]["target"]["oid"] for repo in repos}
    except (ValueError, KeyError, TypeError) as problem:
        raise SyncError(f"gh gave an answer about {organisation} that cannot be read") from problem


def mirror_folder(repo):
    return os.path.join(mirrors(), f"{repo}.git")


def is_there(repo):
    """Whether a copy exists, as far as one look at the disk can tell."""
    return os.path.isfile(os.path.join(mirror_folder(repo), "HEAD"))


def clear_ruins(root):
    """Of a copy that is damaged so badly that git does not know it any more. Only if this tool made it."""
    if not os.path.isdir(root) or run(["git", "--git-dir", root, "rev-parse", "--git-dir"]).returncode == 0:
        return
    marked = run(["git", "config", "--file", os.path.join(root, "config"), "--get", MIRROR_MARK]).stdout.strip() == "true"
    if os.listdir(root) and not marked:
        raise SyncError(f"{root} is not a git repo, and nothing shows that this tool made it. Move it away to get a new copy.")
    shutil.rmtree(root)


def remove_old_locks(root):
    """Of a copy that only this tool writes to, one process at a time: a lock is left from a git that was killed."""
    for here, _, files in itertools.chain([(root, [], os.listdir(root))], os.walk(os.path.join(root, "refs"))):
        for file in files:
            if file.endswith(".lock"):
                os.remove(os.path.join(here, file))


def mirror(repo, commit=None):
    """A bare clone of the main branch under CODE_GRAPH_HOME/repos, brought up to date. Returns its folder.

    commit: where that branch is now, if known. Nothing is fetched when the copy is there already.
    """
    root = mirror_folder(repo)
    clear_ruins(root)
    if os.path.isdir(root):
        if commit and newest(root, "HEAD") == commit:
            return root
        branch = git(root, "symbolic-ref", "HEAD")
        remove_old_locks(root)
        done = run(["git", "-C", root, *WITH_LOGIN, *NO_CLEANING, "fetch", "-q", "origin", f"+HEAD:{branch}"], COPY_TIMEOUT)
        packs = [file for file in os.listdir(os.path.join(root, "objects/pack")) if file.endswith(".pack")]
        if done.returncode == 0 and len(packs) > MANY_PACKS:
            run(["git", "-C", root, "gc", "-q"], COPY_TIMEOUT)
    else:
        unfinished = root + ".part"
        shutil.rmtree(unfinished, ignore_errors=True)
        os.makedirs(os.path.dirname(root), exist_ok=True)
        done = run(["gh", "repo", "clone", repo, unfinished, "--", "--bare", "--single-branch", "-q"], COPY_TIMEOUT)
        if done.returncode == 0:
            git(unfinished, "config", MIRROR_MARK, "true")
            os.replace(unfinished, root)
    if done.returncode:
        raise SyncError(f"{repo}: {done.stderr.strip()}")
    return root


def left_over(organisation, repos, config):
    """Projects whose repo is not in the organisation any more: renamed, moved, archived or deleted."""
    folder = os.path.join(os.path.realpath(mirrors()), organisation).casefold() + os.sep
    current = {os.path.join(os.path.realpath(mirrors()), f"{repo}.git").casefold() for repo in repos}
    places = {name: os.path.realpath(root).casefold() for name, root in config["roots"].items()}
    return sorted(name for name, place in places.items() if place.startswith(folder) and place not in current)


def project_at(folder):
    """The name under which the repo around `folder` is indexed, or None."""
    root = git(folder, "rev-parse", "--show-toplevel")
    if root is None:
        return None
    config, source = conf.load(), origin(root)
    same = [name for name, known in config.get("origins", {}).items() if known == source]
    at_this_place = [name for name in same if os.path.realpath(config["roots"][name]) == os.path.realpath(root)]
    return next(iter(at_this_place or same), None)


def checkout(name, folder):
    """Where the files of a project can be edited: its own folder, or the clone around `folder` when a mirror is indexed."""
    root = conf.root(name)
    if git(root, "rev-parse", "--is-inside-work-tree") == "true":
        return root
    return git(folder, "rev-parse", "--show-toplevel") if project_at(folder) == name else None
