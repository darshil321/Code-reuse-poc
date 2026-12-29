"""Which projects the shared index has now. Looks again every few seconds, so a new commit is found without a restart."""

import threading
import time

from spanner.searching.corpus import Corpus
from spanner.searching.project import SharedProject

SECONDS_BETWEEN_LOOKS = 5


class Catalogue:
    def __init__(self, reader, model, clock=time.monotonic):
        """model: only projects whose vectors were made by the same one can be compared."""
        self.projects, self.names, self.corpus = {}, frozenset(), Corpus()
        self.has_meaning_indexes = False
        self._reader, self._model, self._clock = reader, model, clock
        self._lock, self._looked_at = threading.Lock(), None

    def look(self):
        with self._lock:
            now = self._clock()
            if self._looked_at is None or now - self._looked_at >= SECONDS_BETWEEN_LOOKS:
                self._read()
                self._looked_at = now
        return self

    def _read(self):
        entries = self._reader.repos()
        ready = {entry["name"]: entry for entry in entries if entry["build"] and entry["model"] == self._model}
        self.corpus.follow({name: entry["build"] for name, entry in ready.items()}, self._reader.words_of)
        self.projects = {name: self._project(entry) for name, entry in ready.items()}
        self.names = frozenset(entry["name"] for entry in entries)
        self.has_meaning_indexes = self._reader.has_meaning_indexes()

    def _project(self, entry):
        """The one from before while nothing changed: it may have a copy of the repo open."""
        known = self.projects.get(entry["name"])
        same = known and (known.build, known.is_private) == (entry["build"], entry["is_private"])
        return known if same else SharedProject(self._reader, entry)
