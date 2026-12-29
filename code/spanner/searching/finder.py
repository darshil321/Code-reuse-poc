"""search/finder.py on the shared index: the same questions, the same answers, nothing kept in memory per function."""

from meaning import embedding
from search.finder import Finder
from spanner.searching.catalogue import Catalogue
from spanner.searching.index import SharedIndex


class SharedFinder(Finder):
    def __init__(self, reader, embedder=None, reranker=None):
        self.embedder, self.reranker = embedder or embedding.Embedder(), reranker
        self._reader, self._catalogue = reader, Catalogue(reader, self.embedder.name)

    def load(self, names):
        """Nothing has to be loaded. Returns {name: exception}, like the one it stands for."""
        self._catalogue.look()
        return {}

    def ready(self):
        return len(self._catalogue.look().projects)

    def index(self, repo):
        catalogue = self._catalogue.look()
        if repo not in catalogue.projects:
            raise LookupError(f"{repo!r} is not in the shared index: run python3 shared.py publish {repo}")
        return SharedIndex(self._reader, catalogue, self.embedder)

    def named(self, origin):
        return next((name for name, one in self._catalogue.look().projects.items() if one.origin == origin), None)
