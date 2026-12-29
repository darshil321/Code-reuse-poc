"""One indexed project as it lies on disk: its functions, word counts, meaning vectors and links."""
import os
import sqlite3
from collections import Counter
from functools import cached_property
from urllib.parse import quote

import numpy as np

import conf
import version
from bm25 import Counts, count_words
from feature import Files
from source import Source
from text import tokens, words

SCHEMA_VERSION = 5
COLUMNS = (
    "id", "lang", "component_id", "path", "line", "end_line", "kind", "name", "parent", "exported", "in_test_dir",
    "is_test_case", "signature", "doc", "body_hash", "users", "user_components", "has_test", "changes_30d", "owner",
)
FIELD_WEIGHTS = {"name": 3, "doc": 1.5, "parent": 1, "signature": 0.7, "path": 0.7}
DOC_CHARS = 600
VECTOR_DOC_CHARS = 300
VECTOR_SIGNATURE_CHARS = 200
VECTOR_CODE_CHARS = 2000


class IndexOutdated(RuntimeError):
    """The files on disk were written by another version of this tool."""


class IndexChanging(IndexOutdated):
    """The database and the arrays are not from the same run. Right after a re-index that lasts a moment."""


def load_rows(connection, columns=COLUMNS):
    """Every reusable symbol. The overload lines of one function become one row."""
    query = f"""select {",".join(columns)} from symbol
                where kind in ('function','class','value_fn','method') and is_test_case=0 order by id"""
    first = {}
    for values in connection.execute(query):
        row = dict(zip(columns, values))
        key = (row["path"], row["name"], row["parent"])
        seen = first.get(key)
        first[key] = row if seen is None else {
            **seen,
            "users": max(seen["users"], row["users"]),
            "doc": seen["doc"] or row["doc"],
            "end_line": max(seen["end_line"], row["end_line"]),
            "has_test": seen["has_test"] | row["has_test"],
        }
    return list(first.values())


def about_text(row):
    return f"{words(row['name'])}. {row['doc'][:VECTOR_DOC_CHARS]}\n{row['signature'][:VECTOR_SIGNATURE_CHARS]}"


def code_text(row, code):
    return f"{row['doc'][:VECTOR_DOC_CHARS]}\n{code[:VECTOR_CODE_CHARS]}"


def field_counts(row):
    counts = Counter()
    for word in tokens(row["name"]):
        counts[word] += FIELD_WEIGHTS["name"]
    for word in tokens(row["parent"]):
        counts[word] += FIELD_WEIGHTS["parent"]
    for word in tokens(row["doc"][:DOC_CHARS]):
        counts[word] += FIELD_WEIGHTS["doc"]
    for word in set(tokens(row["signature"])):
        counts[word] += FIELD_WEIGHTS["signature"]
    for word in set(tokens("/".join(row["path"].split("/")[-4:]))):
        counts[word] += FIELD_WEIGHTS["path"]
    return counts


def word_arrays(rows):
    """The word counts to store for `rows`, which must have been loaded with their idents."""
    fields = count_words(field_counts(row) for row in rows)
    identifiers = count_words(Counter(set(tokens(row["idents"]))) for row in rows)
    return {
        **_pack("field", fields),
        **_pack("identifier", identifiers),
        "identifier_chars": np.array([len(row["idents"]) for row in rows], np.int32),
    }


def _pack(name, counts):
    joined = np.frombuffer("\n".join(counts.words).encode(), np.uint8)
    return {f"{name}_words": joined, f"{name}_starts": counts.starts, f"{name}_columns": counts.columns, f"{name}_values": counts.values}


def _unpack(name, stored):
    joined = stored[f"{name}_words"].tobytes().decode()
    return Counts(joined.split("\n") if joined else [], *(stored[f"{name}_{part}"] for part in ("starts", "columns", "values")))


def open_read_only(path):
    """sqlite3.connect() alone would create an empty database where none exists."""
    if not os.path.exists(path):
        raise IndexOutdated(f"{path} is missing: index the repo again with graph.py add")
    return sqlite3.connect(f"file:{quote(path)}?mode=ro", uri=True)


def load_arrays(path, rows, model_name, build):
    """What build_vectors.py wrote, checked to come from the same run as the database."""
    if not os.path.exists(path):
        raise IndexOutdated(f"{path} is missing: index the repo again with graph.py add")
    with np.load(path) as stored:
        same_run = str(stored["build"]) == build and np.array_equal(stored["ids"], [row["id"] for row in rows])
        if str(stored["model"]) != model_name or not same_run:
            raise IndexChanging(f"{path} does not belong to this index: index the repo again with graph.py add")
        return {
            "about": stored["about"], "code": stored["code"], "identifier_chars": stored["identifier_chars"],
            "fields": _unpack("field", stored), "identifiers": _unpack("identifier", stored),
        }


def indexed_commit(name, model_name):
    """The commit a project is indexed at, or None when its files cannot be used and have to be made again."""
    try:
        connection = open_read_only(conf.db(name))
        try:
            written_for, sha = connection.execute("select name,sha from repo").fetchone()
            build, made_by = connection.execute("select id,made_by from build").fetchone()
        finally:
            connection.close()
        with np.load(conf.vectors(name)) as stored:
            whole = str(stored["build"]) == build and str(stored["model"]) == model_name
    except Exception:  # damaged in whatever way: indexing it again repairs it
        return None
    return sha if whole and made_by == version.maker() and written_for == name else None


class Project:
    """No file or process stays open per project, so hundreds of them can be loaded together."""

    def __init__(self, name, model_name):
        self.name, self._database = name, conf.db(name)
        connection = open_read_only(self._database)
        try:
            if connection.execute("pragma user_version").fetchone()[0] != SCHEMA_VERSION:
                raise IndexOutdated(f"{name} was indexed by another version: index it again with graph.py add")
            written_for, self.sha = connection.execute("select name,sha from repo").fetchone()
            if written_for != name:  # Core.db and core.db are one file on many disks
                raise IndexOutdated(f"the index of {name} belongs to {written_for}: index one of them under another name")
            self.build = connection.execute("select id from build").fetchone()[0]
            self.rows = [{**row, "project": name} for row in load_rows(connection)]
            self.components = dict(connection.execute("select id,name from component"))
        finally:
            connection.close()
        self._model_name = model_name
        self.source = Source(conf.root(name), self.sha, branch=conf.branch(name))

    @cached_property
    def files(self):
        """Only made for projects that code is taken from or brought to."""
        return Files(self.source.paths(), self.source.raw)

    def arrays(self):
        """Read from disk each time: the search index keeps them joined, a second copy would only cost memory."""
        return load_arrays(conf.vectors(self.name), self.rows, self._model_name, self.build)

    def is_current(self):
        """False once the project has been indexed again or its repo has moved."""
        followed = self.source.root, self.source.branch
        return followed == (conf.root(self.name), conf.branch(self.name)) and bool(self.query("select 1"))

    def query(self, sql, *values):
        """Nothing when the project was indexed again since it was loaded: the ids of `rows` mean something else there."""
        connection = open_read_only(self._database)
        try:
            connection.execute("begin")  # both reads see the same file
            if connection.execute("select id from build").fetchone() != (self.build,):
                return []
            return connection.execute(sql, values).fetchall()
        finally:
            connection.close()
