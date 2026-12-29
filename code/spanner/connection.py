"""The shared index as the rest of the code asks for it."""

from meaning import reranking
from spanner.address import connect
from spanner.publishing.entries import follow_privacy
from spanner.publishing.publish import publish_what_changed
from spanner.searching.finder import SharedFinder
from spanner.store.reading import Reader
from spanner.store.writing import Writer


def open_shared():
    """(reader, writer)"""
    database = connect()
    return Reader(database), Writer(database)


def shared_finder():
    reader, _ = open_shared()
    return SharedFinder(reader, reranker=reranking.load_reranker())


def publish_all():
    """Returns the problems, one text per project."""
    return publish_what_changed(*open_shared())


def bring_privacy(shared_again=None):
    follow_privacy(*open_shared(), shared_again)
