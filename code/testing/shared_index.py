"""The shared index in tests. store: reads and writes, like the stand-in for Spanner."""

from spanner.publishing.publish import publish_what_changed
from spanner.searching import catalogue
from spanner.searching.finder import SharedFinder
from testing.stand_ins.fake_embedder import FakeEmbedder


def shared_finder(store, monkeypatch):
    """A finder that looks at the index again before every question."""
    monkeypatch.setattr(catalogue, "SECONDS_BETWEEN_LOOKS", 0)
    return SharedFinder(store, FakeEmbedder())


def publish(store):
    assert publish_what_changed(store, store) == []
