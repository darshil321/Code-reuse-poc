"""The questions that the server answers."""

import threading

from meaning import reranking
from search.finder import Finder
from spanner.address import is_shared

_finder = None
_finder_lock = threading.Lock()


def finder():
    global _finder
    with _finder_lock:
        if _finder is None:
            _finder = _shared_finder() if is_shared() else Finder(reranker=reranking.load_reranker())
        return _finder


def _shared_finder():
    from spanner.connection import shared_finder  # needs Google's library, which nobody else has to install

    return shared_finder()


FUNCTIONS = {
    "find": lambda repo, todo, **options: finder().find(repo, todo, **options),
    "near_copy": lambda repo, src, lang, **options: finder().near_copy(repo, src, lang, **options),
    "show": lambda repo, symbol: finder().show(repo, symbol),
    "take": lambda repo, project, symbol, **options: finder().take(repo, project, symbol, **options),
    "who_uses": lambda repo, symbol, **options: finder().who_uses(repo, symbol, **options),
    "named": lambda origin: finder().named(origin),
    "status": lambda repo: finder().status(repo),
}
