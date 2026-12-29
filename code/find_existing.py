#!/usr/bin/env python3
"""find_existing.py REPO "what you need" [--file path/you/are/editing] [--names a,b,c] [--phrases "x|y"] [--draft-file f] [-k 8]   |   find_existing.py REPO --show path#name"""

import argparse
import sys

from agent import client
from agent.texts.search import find_everywhere


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("todo", nargs="?", default="")
    parser.add_argument("--file", default="")
    parser.add_argument("--names", default="")
    parser.add_argument("--phrases", default="")
    parser.add_argument("--draft-file", type=argparse.FileType())
    parser.add_argument("-k", type=int, default=8)
    parser.add_argument("--show")
    parser.add_argument("--hide", default="")
    args = parser.parse_args()
    if args.show:
        for row in client.call("show", repo=args.repo, symbol=args.show):
            print(f"{row['path']}:{row['line']}\n{row['code']}")
        return
    print(
        find_everywhere(
            args.repo,
            todo=args.todo,
            file=args.file,
            k=args.k,
            names=[name for name in args.names.split(",") if name],
            phrases=[phrase for phrase in args.phrases.split("|") if phrase],
            draft=args.draft_file.read() if args.draft_file else "",
            hide=[pair.split("#") for pair in args.hide.split(",") if pair],
        )
    )


if __name__ == "__main__":
    try:
        main()
    except client.ServerError as problem:
        sys.exit(str(problem))
