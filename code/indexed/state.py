"""At which commit a project is indexed."""

import numpy as np

from indexed.arrays import open_read_only
from settings import conf, version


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
