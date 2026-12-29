"""Keep the loaded projects in memory and take in what changes. Safe to use from several threads."""

import threading
import time

from indexed.arrays import IndexChanging
from indexed.project import Project
from search.index import Index
from settings import conf

READ_ATTEMPTS, READ_PAUSE = 3, 0.3


class LoadedProjects:
    def __init__(self, embedder):
        self.embedder = embedder
        self._index = Index([], embedder)
        self._loading = threading.Lock()
        self._problems = {}

    def load(self, names):
        """Search over exactly these projects from now on. Returns {name: exception} for those that could not be loaded.

        Projects that did not change are kept. Questions asked meanwhile are answered from the old index.
        """
        with self._loading:
            return self._load(names)

    def ready(self):
        """How many projects can be searched."""
        return len(self._index.projects)

    def _load(self, names):
        loaded, problems = [], {}
        for name in dict.fromkeys(names):
            try:
                loaded.append(self._read(name))
            except Exception as problem:  # one damaged project must not cost the others; the caller reports it
                problems[name] = problem
        self._index, self._problems = Index(loaded, self.embedder), problems
        return problems

    def _read(self, name):
        """(project, arrays). Reads again when the files were replaced in between."""
        for attempt in range(READ_ATTEMPTS):
            try:
                known = self._index.projects.get(name)
                if known is None or not known.is_current():
                    known = Project(name, self.embedder.name)
                return known, known.arrays()
            except IndexChanging:
                if attempt == READ_ATTEMPTS - 1:
                    raise
                time.sleep(READ_PAUSE)

    def index(self, repo):
        """The search index, with `repo` in it."""
        if repo not in self._index.projects:
            with self._loading:
                if repo not in self._index.projects:
                    self._add(repo)
        return self._index

    def named(self, origin):
        """The name of the project that comes from this address, or None."""
        known = conf.load().get("origins", {})
        return next((name for name in self._index.projects if known.get(name) == origin), None)

    def _add(self, repo):
        problem = self._problems.get(repo)
        if problem is None:  # else it failed before; load() looks at it again when something was indexed
            problem = self._load([*self._index.projects, repo]).get(repo)
        if problem:
            raise problem
