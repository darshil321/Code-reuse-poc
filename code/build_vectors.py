"""build_vectors.py REPO DB VECTORS [MADE_BY]    write what the search needs per function: two meaning vectors (what it says it does, its code) and its words.

DB and VECTORS get the same new id, so vectors of one run are never read with the database of another.
A function in a file that did not change keeps the vectors it had."""
import hashlib
import sqlite3
import sys
import time
import uuid

import numpy as np

import conf
import models
import version
from project import COLUMNS, VECTOR_CODE_CHARS, about_text, code_text, load_rows, word_arrays
from source import Source

KEY_BYTES = 16


def read_code(rows, source):
    """Code per row, read file by file."""
    code = {}
    for row in sorted(rows, key=lambda row: row["path"]):
        code[row["id"]] = source.code(row, limit=VECTOR_CODE_CHARS)  # a line is at least one character
    return code


def text_key(row, made_by):
    """The same for two rows only if they are the same function in the same version of the same file, read by the same code."""
    parts = (made_by, row["path"], row["blob"], row["name"], row["parent"] or "")
    return hashlib.blake2b("\0".join(parts).encode("utf8", "surrogateescape"), digest_size=KEY_BYTES).digest()


def known_vectors(file, model_name):
    """({key: place}, about, code) of the index in use, or nothing when there is none that fits."""
    try:
        with np.load(file) as stored:
            if str(stored["model"]) == model_name:
                keys = stored["keys"].tobytes()
                places = {keys[i : i + KEY_BYTES]: i // KEY_BYTES for i in range(0, len(keys), KEY_BYTES)}
                return places, stored["about"], stored["code"]
    except Exception:  # missing, damaged or of an earlier version: all vectors are made again
        pass
    return {}, None, None


def vectors(rows, keys, source, old_file):
    """(about, code, how many were made now)."""
    embedder = models.Embedder()
    places, old_about, old_code = known_vectors(old_file, embedder.name)
    kept = [i for i, key in enumerate(keys) if key in places]
    new = [i for i, key in enumerate(keys) if key not in places]
    about, code = (np.zeros((len(rows), embedder.size), np.float16) for _ in range(2))
    if kept:
        from_places = [places[keys[i]] for i in kept]
        about[kept], code[kept] = old_about[from_places], old_code[from_places]
    if new:
        changed = [rows[i] for i in new]
        text = read_code(changed, source)
        about[new] = embedder.embed([about_text(row) for row in changed])
        code[new] = embedder.embed([code_text(row, text[row["id"]]) for row in changed])
    return embedder.name, about, code, len(new)


def build(repo, database, target, made_by=None):
    made_by = made_by or version.maker()
    run = uuid.uuid4().hex
    connection = sqlite3.connect(database)
    rows = load_rows(connection, (*COLUMNS, "idents", "blob"))
    sha = connection.execute("select sha from repo").fetchone()[0]
    with connection:
        connection.execute("delete from build")
        connection.execute("insert into build values(?,?)", (run, made_by))
    connection.close()
    keys = [text_key(row, made_by) for row in rows]
    model, about, code, made = vectors(rows, keys, Source(conf.root(repo), sha), conf.vectors(repo))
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


if __name__ == "__main__":
    started = time.time()
    functions, made = build(*sys.argv[1:5])
    print(sys.argv[1], "functions", functions, "vectors made now", made, round(time.time() - started, 1), "s")
