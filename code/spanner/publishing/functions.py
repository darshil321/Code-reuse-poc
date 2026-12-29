"""The functions of a project on this machine, as rows of the shared index."""

import hashlib
import json

from indexed.arrays import load_arrays, open_read_only
from indexed.rows import COLUMNS, load_rows
from indexed.words.text import name_key, tokens
from indexed.words.word_arrays import FIELD_WEIGHTS, field_counts
from meaning.specs import EMBEDDER
from parse.scripts.names import file_name
from settings import conf

AS_THEY_ARE = ("lang", "path", "line", "end_line", "kind", "name", "parent", "signature", "doc", "users", "changes_30d")
YES_OR_NO = ("exported", "in_test_dir", "has_test")


def functions_of(repo):
    """(rows, {number in the local index: id})"""
    connection = open_read_only(conf.db(repo))
    try:
        found = load_rows(connection, (*COLUMNS, "idents"))
        packages = dict(connection.execute("select id, name from component"))
        numbers = connection.execute("select id, path, parent, name from symbol").fetchall()
        build = connection.execute("select id from build").fetchone()[0]
    finally:
        connection.close()
    arrays = load_arrays(conf.vectors(repo), found, EMBEDDER.name, build)
    rows = [_row(repo, row, packages, arrays["about"][i], arrays["code"][i]) for i, row in enumerate(found)]
    ids = {number: _id(repo, *place) for number, *place in numbers}  # all declarations of one function have one id
    there = {row["id"] for row in rows}
    return rows, {number: id_ for number, id_ in ids.items() if id_ in there}


def _row(repo, row, packages, about, code):
    made = {
        "id": _id(repo, row["path"], row["parent"], row["name"]),
        "repo": repo,
        **{column: _filled(row[column], column) for column in AS_THEY_ARE},
        **{column: bool(row[column]) for column in YES_OR_NO},
        "name_key": name_key(row["name"]),
        "file_name": file_name(row["path"]),
        "owner": row["owner"] or "",
        "package": packages.get(row["component_id"]) or "",
        "words": " ".join(_weighted_words(row)),
        "identifiers": " ".join(sorted(set(tokens(row["idents"])))),
        "identifier_chars": len(row["idents"]),
        "about": about.astype(float).tolist(),
        "code": code.astype(float).tolist(),
    }
    return {**made, "digest": _hash(EMBEDDER.name, *map(str, made.values()))}


def _id(repo, path, parent, name):
    """Stays the same when the function moves within its file. The rows of a repo lie side by side."""
    return f"{repo}:{_hash(path, parent, name)}"


def _weighted_words(row):
    """Every word as often as it counts, because Spanner scores a word by how often it is there."""
    once = min(FIELD_WEIGHTS.values())
    return (word for word, count in field_counts(row).items() for _ in range(round(count / once)))


def _filled(value, column):
    """Spanner has no empty numbers here, and the search expects none."""
    return value if value is not None else 0 if column in ("users", "changes_30d") else ""


def _hash(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:32]
