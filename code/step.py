"""step.py scan|build_db|build_vectors ARGUMENTS    one step of indexing, in a process of its own: it can crash or take too
long without taking graph.py with it."""

import importlib
import sys

STEPS = {"scan": "parse.scan.scan", "build_db": "indexing.database", "build_vectors": "indexing.vectors.make"}


def main():
    name, *arguments = sys.argv[1:]
    importlib.import_module(STEPS[name]).main(arguments)


if __name__ == "__main__":
    main()
