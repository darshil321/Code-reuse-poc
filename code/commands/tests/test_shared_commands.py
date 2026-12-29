"""graph.py keeps the shared index up to date where there is one."""

import pytest

from commands.privacy import set_private
from commands.upkeep.sync import sync
from testing.sample_repos.small_repos import small_repo
from testing.stand_ins.spanner import FakeSpanner

pytest.importorskip("google.cloud.spanner", reason="needs spanner/requirements.txt")
from spanner import connection  # noqa: E402


@pytest.fixture
def store(pipeline, tmp_path, monkeypatch):
    made = FakeSpanner()
    monkeypatch.setenv("CODE_GRAPH_SPANNER", "project/instance/database")
    monkeypatch.setattr(connection, "open_shared", lambda: (made, made))
    small_repo(tmp_path / "all/one", "x")
    small_repo(tmp_path / "all/two", "y")
    assert sync(str(tmp_path / "all")) == []
    return made


def test_sync_publishes_what_it_indexed(store):
    assert {name for name, entry in store.entries.items() if entry["build"]} == {"one", "two"}


def test_private_holds_at_once_and_share_undoes_it(store):
    set_private("one", True)
    assert store.entries["one"]["is_private"] and not store.entries["two"]["is_private"]
    set_private("one", False)
    assert not store.entries["one"]["is_private"]


def test_sync_says_when_the_shared_index_cannot_be_reached(store, monkeypatch, tmp_path):
    monkeypatch.setattr(store, "repos", lambda: 1 / 0)
    assert sync(str(tmp_path / "all")) == ["the shared index: division by zero"]
