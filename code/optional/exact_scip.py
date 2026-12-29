"""python3 -m optional.exact_scip REPO REFERENCES ROOT    compare guessed call links with SCIP references (TypeScript).

A guess is right if SCIP says the same definition is used inside the same function. REFERENCES: what scip_dump.mjs wrote.
The exact links are added to the index afterwards."""

import sqlite3
import sys

from optional.scip_links import read_references
from optional.scip_store import guessed_links, store_links
from settings import conf


def main():
    repo, references, root = sys.argv[1:4]
    connection = sqlite3.connect(conf.db(repo))
    exact, calls, unknown = read_references(connection, references, root)
    print(
        repo,
        "references to stored symbols",
        len(exact),
        "of which calls",
        len(calls),
        "references to things not stored (types, fields, locals)",
        unknown,
    )
    _compare(guessed_links(connection, {file for file, _, _ in exact}), exact, set(calls))
    store_links(connection, repo, calls)


def _compare(guessed, exact, calls):
    """guessed: {how it was guessed: links}"""
    for how, links in sorted(guessed.items()):
        print(f"  guessed by {how:13s}{len(links):7d} right {_share(links & exact, links)}")
    everything = set().union(*guessed.values())
    sure = set().union(*(links for how, links in guessed.items() if how != "name_only"))
    for label, links in ((f"all {len(everything)}", everything), ("without name_only", sure)):
        print(f"  {label} right {_share(links & exact, links)} finds {_share(links & calls, calls)} of exact calls")


def _share(part, whole):
    return f"{len(part) / len(whole):.1%}" if whole else "none"


if __name__ == "__main__":
    main()
