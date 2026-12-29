"""What made an index: the code that reads and stores, and the parsers. A project indexed by anything else is indexed again."""
import hashlib
import os
from functools import lru_cache
from importlib import metadata

import conf

READS = ("extract.py", "languages.py", "sharing.py", "scan.py")
STORES = ("imports.py", "build_db.py", "build_vectors.py", "project.py", "models.py", "source.py", "text.py", "bm25.py", "schema_sqlite.sql")


@lru_cache(maxsize=None)
def _of(files):
    digest = hashlib.sha1()
    for file in files:
        with open(os.path.join(conf.HERE, file), "rb") as handle:
            digest.update(handle.read())
    parsers = {f"{found.name} {found.version}" for found in metadata.distributions() if (found.name or "").lower().startswith("tree")}
    digest.update("\n".join(sorted(parsers)).encode())
    return digest.hexdigest()


def look_again():
    """For a process that runs for weeks: this tool may have been updated meanwhile."""
    _of.cache_clear()


def reader():
    """Changes when a file could be read differently than before."""
    return _of(READS)


def maker():
    """Changes when anything in the index could be different."""
    return _of(READS + STORES)
