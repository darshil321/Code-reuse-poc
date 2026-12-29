"""The three projects, published to a stand-in for Spanner."""

import pytest

from testing.shared_index import publish
from testing.stand_ins.spanner import FakeSpanner


@pytest.fixture
def store(projects):
    made = FakeSpanner()
    publish(made)
    made.written.clear()
    return made
