#!/usr/bin/env python3
"""shared.py setup           make the tables of the shared index in the Spanner database that CODE_GRAPH_SPANNER names
shared.py publish [NAME]   send what changed in the projects that graph.py has indexed here (NAME: only this one)
shared.py vectors          make the indexes for the search by meaning, once the first projects are in; later: sort them again
shared.py list             what is in the shared index
shared.py remove NAME      take a project out of it (what graph.py has on this machine stays)"""

import argparse
import sys

from settings import conf
from spanner.address import connect, make_emulated_instance
from spanner.connection import open_shared
from spanner.publishing.entries import show, take_out
from spanner.publishing.publish import publish_what_changed
from spanner.schema.make import index_meaning, make_tables


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("name", nargs="?")
    args = parser.parse_args()
    if args.command == "remove" and not args.name:
        parser.error("remove needs a name")
    COMMANDS[args.command](args.name)


def _setup(_):
    make_emulated_instance()
    make_tables(connect)
    print("ready: run shared.py publish")


def _publish(name):
    if name:
        conf.root(name)  # says so when there is no such project
    problems = publish_what_changed(*open_shared(), only=name)
    if problems:
        sys.exit("\n".join(problems))


def _index_meaning(_):
    index_meaning(connect())
    print("ready")


COMMANDS = {
    "setup": _setup,
    "publish": _publish,
    "vectors": _index_meaning,
    "list": lambda _: show(open_shared()[0]),
    "remove": lambda name: take_out(*open_shared(), name),
}


if __name__ == "__main__":
    try:
        main()
    except conf.UnknownRepo as problem:
        sys.exit(str(problem))
