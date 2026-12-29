"""The shop and the three projects, in a stand-in for the shared index."""

import pytest

from testing.shared_index import publish, shared_finder
from testing.stand_ins.spanner import FakeSpanner


@pytest.fixture
def shared_shop(shop, monkeypatch):
    store = FakeSpanner()
    publish(store)
    return shared_finder(store, monkeypatch)


@pytest.fixture
def store(projects):
    made = FakeSpanner()
    publish(made)
    return made


@pytest.fixture
def shared(store, monkeypatch):
    return shared_finder(store, monkeypatch)
