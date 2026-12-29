"""What made an index: the code that reads and stores, and the parsers. A project indexed by anything else is indexed again."""

import hashlib
from functools import lru_cache
from importlib import metadata
from pathlib import Path

from settings import conf

READS = ("parse",)
STORES = ("link", "indexing", "indexed", "meaning")


def reader():
    """Changes when a file could be read differently than before."""
    return _of(READS)


def maker():
    """Changes when anything in the index could be different."""
    return _of(READS + STORES)


def look_again():
    """For a process that runs for weeks: this tool may have been updated meanwhile."""
    _of.cache_clear()


@lru_cache(maxsize=None)
def _of(folders):
    digest = hashlib.sha1()
    for file in _files(folders):
        digest.update(file.read_bytes())
    digest.update("\n".join(_parsers()).encode())
    return digest.hexdigest()


def _files(folders):
    """The code and the database layout in these folders, without their tests."""
    found = (file for folder in folders for file in sorted((Path(conf.HERE) / folder).rglob("*")))
    return [file for file in found if file.suffix in (".py", ".sql") and "tests" not in file.parts[-2:]]


def _parsers():
    installed = ((found.name or "", found.version) for found in metadata.distributions())
    return sorted({f"{name} {version}" for name, version in installed if name.lower().startswith("tree")})
