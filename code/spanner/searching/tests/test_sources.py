"""Where the code itself is read from."""

import pytest

from projects.git import SyncError
from settings import conf
from settings.locks import write_config
from spanner.searching import sources
from testing.sample_repos.three_projects import QUESTION

ADDRESS = "github.com/acme/second"


@pytest.fixture
def elsewhere(shared, store, projects, monkeypatch):
    """The server is on another machine, which has no copy of the second project. Returns (finder, repos it asked for)."""
    store.entries["second"].update(origin=ADDRESS, build="newer")
    config = conf.load()
    for part in ("roots", "origins"):
        config[part].pop("second")
    write_config(config)
    asked = []

    def mirror(repo):
        asked.append(repo)
        return str(projects / "second")

    monkeypatch.setattr(sources, "mirror", mirror)
    return shared, asked


def test_a_search_never_waits_for_a_copy(elsewhere):
    shared, asked = elsewhere
    (found,) = shared.find("second", **QUESTION)
    assert found["symbol"] == "src/net.ts#clientIp" and found["import"] is None
    assert shared.status("second")["commits_behind"] is None and asked == []


def test_a_copy_is_made_when_the_code_is_read(elsewhere):
    shared, asked = elsewhere
    assert "x-forwarded-for" in shared.show("second", "src/net.ts#clientIp")[0]["code"]
    assert "x-forwarded-for" in shared.take("first", "second", "src/net.ts#clientIp")["code"]
    assert asked == ["acme/second"]


def test_a_repo_that_is_not_on_github_has_to_be_here(elsewhere, store):
    store.entries["second"].update(origin="gitlab.com/acme/second", build="newest")
    with pytest.raises(SyncError, match="is not on this machine"):
        elsewhere[0].show("second", "src/net.ts#clientIp")


def test_a_commit_that_is_gone_is_said(elsewhere, store):
    store.entries["second"].update(commit="0" * 40, build="newest")
    with pytest.raises(SyncError, match="publish it again"):
        elsewhere[0].show("second", "src/net.ts#clientIp")
