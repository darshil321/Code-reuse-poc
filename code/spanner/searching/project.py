"""One project of the shared index. It answers what indexed/project.py answers."""

from functools import cached_property

from bring.feature.files import Files
from indexed.source import Source
from indexed.uses import MOST_USES, uses
from spanner.searching.sources import root_at_hand, source_of


class SharedProject:
    def __init__(self, reader, entry):
        self.name, self.origin, self.sha, self.build = (entry[key] for key in ("name", "origin", "commit", "build"))
        self.functions, self.is_private = entry["functions"], entry["is_private"]
        self._reader = reader

    @cached_property
    def at_hand(self):
        """The source, or None when this machine has no copy of the repo: a search must not wait for one."""
        root = root_at_hand(self.origin, self.sha)
        return Source(root, self.sha) if root else None

    @cached_property
    def source(self):
        self.at_hand = self.at_hand or source_of(self.origin, self.sha)
        return self.at_hand

    @cached_property
    def files(self):
        """Only made for projects that code is taken from or brought to."""
        return Files(self.source.paths(), self.source.raw)

    def package_of(self, row):
        return row["package"]

    def exports_of(self, path):
        return self._reader.exports_of(self.name, path)

    def calls_of(self, id_):
        return self._reader.calls_of(id_)

    def uses_of(self, id_, depth):
        return uses(lambda targets: self._reader.links_to(targets, MOST_USES), id_, depth)
