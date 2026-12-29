"""build_vectors REPO DATABASE VECTORS [MADE_BY]    write what the search needs per function: two meaning vectors (what it
says it does, its code) and its words.

DATABASE and VECTORS get the same new id, so vectors of one run are never read with the database of another.
A function in a file that did not change keeps the vectors it had.
"""

import sqlite3
import time
import uuid

import numpy as np

from indexed.rows import COLUMNS, load_rows
from indexed.source import Source
from indexed.words.word_arrays import word_arrays
from indexing.vectors.known import known_vectors, text_key
from indexing.vectors.texts import about_text, code_texts
from meaning import embedding
from settings import conf, version


def main(arguments):
    started = time.time()
    functions, made = build(*arguments)
    print(arguments[0], "functions", functions, "vectors made now", made, round(time.time() - started, 1), "s")


def build(repo, database, target, made_by=None):
    """(number of functions, how many vectors were made now)"""
    made_by, run = made_by or version.maker(), uuid.uuid4().hex
    rows, commit = _read_and_sign(database, run, made_by)
    keys = [text_key(row, made_by) for row in rows]
    model, about, code, made = _vectors(rows, keys, Source(conf.root(repo), commit), conf.vectors(repo))
    np.savez(
        target,
        build=run,
        model=model,
        ids=np.array([row["id"] for row in rows], np.int64),
        keys=np.frombuffer(b"".join(keys), np.uint8),
        about=about,
        code=code,
        **word_arrays(rows),
    )
    return len(rows), made


def _read_and_sign(database, run, made_by):
    """(functions, commit). The database gets the id of this run."""
    connection = sqlite3.connect(database)
    rows = load_rows(connection, (*COLUMNS, "idents", "blob"))
    commit = connection.execute("select sha from repo").fetchone()[0]
    with connection:
        connection.execute("delete from build")
        connection.execute("insert into build values(?,?)", (run, made_by))
    connection.close()
    return rows, commit


def _vectors(rows, keys, source, old_file):
    """(name of the model, about, code, how many were made now)."""
    embedder = embedding.Embedder()
    places, old_about, old_code = known_vectors(old_file, embedder.name)
    kept = [i for i, key in enumerate(keys) if key in places]
    new = [i for i, key in enumerate(keys) if key not in places]
    about, code = (np.zeros((len(rows), embedder.size), np.float16) for _ in range(2))
    if kept:
        from_places = [places[keys[i]] for i in kept]
        about[kept], code[kept] = old_about[from_places], old_code[from_places]
    if new:
        changed = [rows[i] for i in new]
        about[new] = embedder.embed([about_text(row) for row in changed])
        code[new] = embedder.embed(code_texts(changed, source))
    return embedder.name, about, code, len(new)
