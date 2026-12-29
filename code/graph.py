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

import os
import subprocess
import sys

from commands import listing
from commands.add import add
from commands.arguments import parse_arguments
from commands.follow import follow, unfollow
from commands.models import fetch_models, require_models
from commands.privacy import set_private
from commands.remove import remove
from commands.upkeep.look import look
from commands.upkeep.sync import sync
from commands.upkeep.watch import Watcher
from indexed.arrays import IndexOutdated
from projects import git, processes
from settings import conf


def main():
    args = parse_arguments(__doc__)
    processes.end_when_told()
    COMMANDS[args.command](args)


def _sync(args):
    problems = sync(args.what, args.github, args.owner)
    if problems:
        sys.exit("\n".join(problems))


def _watch(args):
    require_models()

    def sync_what_changed(seen):
        return sync(args.what, args.github, args.owner, seen)

    Watcher(lambda: look(args.what, args.github), sync_what_changed, args.every).run()


COMMANDS = {
    "models": lambda args: fetch_models(),
    "add": lambda args: add(args.what, args.name),
    "sync": _sync,
    "watch": _watch,
    "follow": lambda args: follow(args.what),
    "unfollow": lambda args: unfollow(args.what),
    "private": lambda args: set_private(args.what, True),
    "share": lambda args: set_private(args.what, False),
    "remove": lambda args: remove(args.what),
    "list": lambda args: listing.show_list(),
    "stats": lambda args: listing.show_stats(args.what),
}


if __name__ == "__main__":
    try:
        main()
    except (conf.UnknownRepo, IndexOutdated, git.SyncError) as problem:
        sys.exit(str(problem))
    except subprocess.CalledProcessError as problem:
        what = problem.cmd[2] if os.path.basename(problem.cmd[1]) == "step.py" else problem.cmd[0]
        sys.exit(f"{what} failed; nothing was changed")
