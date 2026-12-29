#!/usr/bin/env python3
"""graph.py models                       download the two search models once (about 180 MB, checksums verified)
graph.py add /path/to/repo [--name N]    index the repo at HEAD and make it searchable (a git repo; nothing in it is run or installed)
graph.py sync FOLDER                     index every git repo under a folder at its main branch; run it again to index only what changed
                                         (--owner ORG: only those cloned from that GitHub owner)
graph.py sync --github ORG               the same for every repo of a GitHub organisation (uses your `gh` login, keeps copies under repos/)
graph.py watch [FOLDER] [--github ORG]    keep running: look for new commits every minute (--every SECONDS) and index only those
graph.py follow /path/to/your/clone      index what is checked out there, also commits that are not merged (undo: graph.py unfollow NAME)
graph.py private NAME                    never show this project's code to people working on another one (undo: graph.py share NAME)
graph.py remove NAME                     forget a project and delete its index (never the repo itself)
graph.py list                            what is indexed, and how far each index is behind its repo
graph.py stats N                         sizes, link quality, how many functions have a doc comment"""
import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import conf
import fleet
import models
import private
import processes
import version
import watch
from project import IndexOutdated, indexed_commit, open_read_only
from source import Source

FETCHES_AT_ONCE = 8
STEP_TIMEOUT = 900  # the largest repo tried, 94,000 files, needs less than a minute in all; the others wait that long
REPO_NAME = re.compile(r"[\w][\w.-]*")


@contextmanager
def locked(path, waiting=None):
    """One process at a time. The system releases the lock when the process ends, also after a crash."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if waiting:
                print(waiting, flush=True)
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def config_lock():
    """For the moment it takes to change config.json: each has to see what the others wrote."""
    return locked(conf.P + ".lock")


def run_lock():
    """For a whole add, sync or remove: a name that is free now must not be taken by another run in between."""
    return locked(conf.P + ".run.lock", "waiting for another graph.py to finish")


def write_config(config):
    """Readers see the old file or the new one, never half of it."""
    os.makedirs(conf.DATA, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=conf.DATA, suffix=".part", delete=False) as handle:
        json.dump(config, handle, indent=1)
    os.replace(handle.name, conf.P)


def step(script, *arguments):
    command = [sys.executable, os.path.join(conf.HERE, script), *arguments]
    processes.run(command, STEP_TIMEOUT).check_returncode()


def fetch_models():
    for spec in (models.EMBEDDER, models.RERANKER):
        print(spec.name, "already here" if models.installed(spec) else "downloading", flush=True)
        models.download(spec)


def entry(name):
    """What config.json says about a project, in the form that register() takes."""
    config = conf.load()
    return {
        "root": config["roots"].get(name),
        "ready": name in config["preload"],
        "branch": conf.branch(name),
        "source": config.get("origins", {}).get(name),
    }


def privacy(config):
    """The private list, and how often somebody changed it by hand."""
    return config.get("private", []), config.get("private_asked", 0)


def register(name, root, ready, branch="HEAD", source=None, back_to=None):
    """Point `name` at the repository `source` in `root`. Only a ready project is loaded by the server. root=None forgets it.

    back_to: the privacy() from before a run that failed. It comes back too, unless somebody changed it since: then what is
    marked stays marked, because hiding too much is the smaller mistake.
    """
    with config_lock():
        config = conf.load()

        def settled(part, value):
            others = {other: known for other, known in config.get(part, {}).items() if other != name}
            return others if value is None else {**others, name: value}

        (groups, asked), preload = privacy(config), set(config["preload"]) - {name}
        if back_to:
            groups = back_to[0] if asked == back_to[1] else groups
        elif root is not None:
            groups = private.follow(groups, name, root, source)
        followed = config.get("followed", [])
        write_config({
            **config,
            "roots": settled("roots", root),
            "origins": settled("origins", source),
            "branches": settled("branches", None if branch == "HEAD" else branch),
            "private": groups,
            "followed": [other for other in followed if other != name or root is not None],
            "preload": sorted(preload | {name} if ready else preload),
        })


def build(name, sha):
    """Write database and vectors next to the old ones and swap both at the end."""
    made_by = version.maker()  # from before the first step: an update of this tool in between must show
    database, vectors = conf.db(name), conf.vectors(name)
    new_database, new_vectors = database + ".part", vectors + ".part.npz"
    try:
        for leftover in (new_database, new_vectors):
            if os.path.exists(leftover):
                os.remove(leftover)
        read_files(name, sha)
        step("build_db.py", name, new_database)
        step("build_vectors.py", name, new_database, new_vectors, made_by)
        os.replace(new_vectors, vectors)
        os.replace(new_database, database)
    finally:
        for leftover in (new_database, new_vectors):
            if os.path.exists(leftover):
                os.remove(leftover)


def read_files(name, sha):
    arguments = "scan.py", name, sha, str(max(1, (os.cpu_count() or 2) - 1))
    try:
        step(*arguments)
    except subprocess.CalledProcessError as problem:
        if problem.returncode >= 0:
            raise
        step(*arguments, "careful")  # a file crashed the parser itself: find it and go on without it


def require_models():
    if not models.installed(models.EMBEDDER):
        sys.exit("the search models are missing: run python3 graph.py models")


def check_name(name, root, chosen):
    if not REPO_NAME.fullmatch(name):
        sys.exit(f"{name!r} cannot be used as a name: letters, digits, dot, dash and underscore only")
    roots = conf.load()["roots"]
    if roots.get(name) not in (None, root) and not chosen:
        sys.exit(f"{name} already stands for {roots[name]}: pass --name to replace it or to pick another name")
    alike = [other for other in roots if other != name and other.casefold() == name.casefold()]
    if alike:  # on many disks both would be the same file
        sys.exit(f"{name} differs from {alike[0]} only in upper and lower case: pass --name to pick another name")


def add(path, name=None):
    root = os.path.realpath(path)
    chosen, name = bool(name), name or os.path.basename(root)
    require_models()
    with run_lock():
        check_name(name, root, chosen)
        try:
            index(name, root, "HEAD")
        except fleet.SyncError as problem:
            sys.exit(str(problem))
    print("indexed", name, "- a running server.py picks it up by itself")


def index(name, root, branch):
    """Index `branch` of the repo at `root`. When that fails, whatever was there before stays in use."""
    commit = fleet.newest(root, branch)
    if commit is None:
        raise fleet.SyncError(f"{root} is not a git repo with a commit")
    wanted, old = {"root": root, "branch": branch, "source": fleet.origin(root)}, entry(name)
    before = privacy(conf.load())
    register(name, ready=old["ready"] and old["root"] == root, **wanted)  # private from here on, before its code is searchable
    try:
        build(name, commit)
    except BaseException:
        register(name, **old, back_to=before)
        raise
    register(name, ready=True, **wanted)


def already_there(heads):
    """The repos of {owner/name: newest commit} whose index is at that commit. Asks neither git nor GitHub, so hundreds cost nothing."""
    config = conf.load()
    names = {root: name for name, root in config["roots"].items() if name in config["preload"]}

    def is_there(repo, commit):
        name = names.get(fleet.mirror_folder(repo))
        return name is not None and fleet.is_there(repo) and commit == indexed_commit(name, models.EMBEDDER.name)

    return {repo for repo, commit in heads.items() if is_there(repo, commit)}


def newest_mirrors(heads):
    """(folders, problems) for the repos in {owner/name: newest commit}, fetched several at a time."""

    def fetch(repo):
        try:
            return fleet.mirror(repo, heads[repo]), None
        except (fleet.SyncError, OSError) as problem:
            return None, str(problem)

    with ThreadPoolExecutor(FETCHES_AT_ONCE) as pool:
        fetched = list(pool.map(fetch, heads))
    return [root for root, _ in fetched if root], [problem for _, problem in fetched if problem]


def bring_up_to_date(name, root):
    """Index the shared main branch of a project, or what its user follows, unless that is what is indexed. Returns whether it had to."""
    branch = "HEAD" if name in conf.followed() else fleet.main_branch(root)
    newest = fleet.newest(root, branch)
    if newest is None or name not in conf.load()["roots"] or newest != indexed_commit(name, models.EMBEDDER.name):
        index(name, root, branch)
        return True
    wanted = {"root": root, "ready": True, "branch": branch, "source": fleet.origin(root)}
    if entry(name) != wanted:
        register(name, **wanted)
    return False


def followed_roots():
    """{name: folder} of the clones their users follow. They count wherever they are."""
    return {name: conf.root(name) for name in sorted(conf.followed())}


def look(folder=None, organisation=None):
    """What the repos are at now. Cheap: nothing is fetched."""
    roots = [*(fleet.repos_under(folder) if folder else ()), *followed_roots().values()]
    here = {root: (fleet.newest(root, "HEAD"), fleet.newest(root, "origin/HEAD")) for root in roots}
    return here, fleet.github_heads(organisation) if organisation else None


def sync(folder=None, organisation=None, owner=None, seen=None):
    """Returns the problems, one text per project that could not be indexed. The other projects are not held up.

    seen: the answer of look(), when it was asked just before.
    """
    require_models()
    version.look_again()
    with run_lock():
        here, heads = seen or look(folder, organisation)
        settled = already_there(heads or {})
        roots, problems = newest_mirrors({repo: commit for repo, commit in (heads or {}).items() if repo not in settled})
        roots, outcomes = [*roots, *here], [False] * len(settled)
        for name, root in {**fleet.choose(roots, conf.load(), owner), **followed_roots()}.items():
            try:
                outcomes.append(bring_up_to_date(name, root))
            except Exception as problem:  # whatever is wrong with one repo is reported, and the next one gets its turn
                problems.append(f"{name}: {problem}")
        for name in fleet.left_over(organisation, heads, conf.load()) if organisation else ():
            print(f"{name}: its repo is not in {organisation} any more. To stop finding its old code: python3 graph.py remove {name}")
    print(f"{outcomes.count(True)} indexed, {outcomes.count(False)} already up to date, {len(problems)} failed", flush=True)
    return problems


def set_followed(name, wanted):
    with config_lock():
        config = conf.load()
        others = [other for other in config.get("followed", []) if other != name]
        write_config({**config, "followed": sorted([*others, name]) if wanted else others})


def follow(path):
    """Index what is checked out in this clone from now on. Every sync keeps to that."""
    root = fleet.git(path, "rev-parse", "--show-toplevel")
    if root is None:
        raise fleet.SyncError(f"{path} is not in a git repo with files")
    require_models()
    with run_lock():
        name = fleet.project_at(root) or next(iter(fleet.choose([root], conf.load())))
        index(name, os.path.realpath(root), "HEAD")
        set_followed(name, True)
    print(f"{name} now shows what is checked out in {root}, as soon as it is committed")


def unfollow(name):
    """Back to the main branch that the team shares."""
    root = conf.root(name)
    require_models()
    with run_lock():
        set_followed(name, False)
        bring_up_to_date(name, root)
    print(f"{name} shows the shared main branch again")


def remove(name):
    """Delete what this tool wrote about a project. If its repository is private, it still is when it comes back."""
    with run_lock():
        root = conf.root(name)
        written = conf.db(name), conf.vectors(name), conf.scan(name)
        register(name, None, False)
        for file in written:
            if os.path.exists(file):
                os.remove(file)
        if fleet.is_mirror(root) and root not in conf.load()["roots"].values():
            shutil.rmtree(root)
    print("removed", name)


def set_private(name, wanted):
    """For the repository behind `name`, so for its other names and clones as well. Prints every name that changes."""
    if wanted or name not in conf.private():
        conf.root(name)
    with config_lock():
        config = conf.load()
        before = conf.private()
        groups = private.mark(config, name) if wanted else private.share(config.get("private", []), name)
        write_config({**config, "private": groups, "private_asked": config.get("private_asked", 0) + 1})
        changed = conf.private() ^ before
    print(", ".join(sorted(changed | {name})), "searched only from inside" if wanted else "shown to people working on other projects")


def show_list():
    hidden = conf.private()
    for name, root in conf.load()["roots"].items():
        sha = indexed_commit(name, models.EMBEDDER.name)
        if sha is None:
            print(name, root, "not indexed, or by another version of this tool: run graph.py sync or add")
            continue
        behind = Source(root, sha, branch=conf.branch(name)).commits_behind()
        notes = [note for note, holds in (("private", name in hidden), ("follows your clone", name in conf.followed())) if holds]
        print(name, root, "indexed at", sha[:12], "commits behind:", "unknown" if behind is None else behind, *notes)


def show_stats(name):
    connection = open_read_only(conf.db(name))

    def query(sql):
        return connection.execute(sql).fetchall()

    print("components by kind", query("select kind,count(*) from component group by 1 order by 2 desc"))
    print("symbols by language", query("select lang,count(*) from symbol group by 1"))
    print("links by origin", query("select kind,how,confidence,count(*) from edge group by 1,2,3 order by 4 desc"))
    documented = "select round(100.0*avg(doc!=''),1)||'%' from symbol where exported=1 and in_test_dir=0"
    print("exported with a doc comment", query(documented))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["models", "add", "sync", "watch", "follow", "unfollow", "private", "share", "remove", "list", "stats"])
    parser.add_argument("what", nargs="?")
    parser.add_argument("--name")
    parser.add_argument("--github", metavar="ORG")
    parser.add_argument("--owner", help="with sync FOLDER: only repos cloned from this GitHub owner")
    parser.add_argument("--every", type=int, default=watch.EVERY, metavar="SECONDS", help="with watch: how often to look for new commits")
    args = parser.parse_args()
    if args.command not in ("models", "list") and not args.what and not (args.command in ("sync", "watch") and args.github):
        parser.error(f"{args.command} needs {'a folder' if args.command in ('add', 'sync', 'watch', 'follow') else 'a name'}")
    if args.every < watch.SHORTEST:
        parser.error(f"--every must be at least {watch.SHORTEST} seconds")
    processes.end_when_told()
    if args.command == "models":
        fetch_models()
    elif args.command == "add":
        add(args.what, args.name)
    elif args.command == "sync":
        problems = sync(args.what, args.github, args.owner)
        if problems:
            sys.exit("\n".join(problems))
    elif args.command == "watch":
        require_models()
        watch.Watcher(lambda: look(args.what, args.github), lambda seen: sync(args.what, args.github, args.owner, seen), args.every).run()
    elif args.command == "follow":
        follow(args.what)
    elif args.command == "unfollow":
        unfollow(args.what)
    elif args.command in ("private", "share"):
        set_private(args.what, args.command == "private")
    elif args.command == "remove":
        remove(args.what)
    elif args.command == "list":
        show_list()
    else:
        show_stats(args.what)


if __name__ == "__main__":
    try:
        main()
    except (conf.UnknownRepo, IndexOutdated, fleet.SyncError) as problem:
        sys.exit(str(problem))
    except subprocess.CalledProcessError as problem:
        sys.exit(f"{os.path.basename(problem.cmd[1])} failed; nothing was changed")
