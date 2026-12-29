"""Open the files of one index, and refuse those that do not belong together."""

import os
import sqlite3
from urllib.parse import quote

import numpy as np

from indexed.words.word_arrays import unpack


class IndexOutdated(RuntimeError):
    """The files on disk were written by another version of this tool."""


class IndexChanging(IndexOutdated):
    """The database and the arrays are not from the same run. Right after a re-index that lasts a moment."""


def open_read_only(path):
    """sqlite3.connect() alone would create an empty database where none exists."""
    if not os.path.exists(path):
        raise IndexOutdated(f"{path} is missing: index the repo again with graph.py add")
    return sqlite3.connect(f"file:{quote(path)}?mode=ro", uri=True)


def load_arrays(path, rows, model_name, build):
    """What the last step of indexing wrote, checked to come from the same run as the database."""
    if not os.path.exists(path):
        raise IndexOutdated(f"{path} is missing: index the repo again with graph.py add")
    with np.load(path) as stored:
        same_run = str(stored["build"]) == build and np.array_equal(stored["ids"], [row["id"] for row in rows])
        if str(stored["model"]) != model_name or not same_run:
            raise IndexChanging(f"{path} does not belong to this index: index the repo again with graph.py add")
        return {
            "about": stored["about"],
            "code": stored["code"],
            "identifier_chars": stored["identifier_chars"],
            "fields": unpack("field", stored),
            "identifiers": unpack("identifier", stored),
        }
