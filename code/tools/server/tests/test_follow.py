"""A running server takes in what is indexed meanwhile."""

import time
from types import SimpleNamespace

import pytest

from testing.indexing import index_repo
from testing.repos import run_git, write
from testing.sample_repos.three_projects import SLUG, places
from tools.server import follow, functions


@pytest.fixture
def finder(finder_of_three):
    return finder_of_three


def follow_for(monkeypatch, looks, seen, between=lambda look: None):
    """Run the server's loop for a number of looks. `between` is called before each."""

    class Stop(BaseException):
        pass

    count = iter(range(looks))

    def nap(seconds):
        look = next(count, None)
        if look is None:
            raise Stop
        between(look)

    monkeypatch.setattr(follow, "time", SimpleNamespace(sleep=nap, monotonic=time.monotonic))
    with pytest.raises(Stop):
        follow.follow_changes(seen=seen)


def test_a_running_server_follows_changes(finder, projects, monkeypatch, capsys):
    monkeypatch.setattr(functions, "_finder", finder)

    def change(look):
        if look == 1:
            write(projects / "second", {"src/net.ts": SLUG.replace("makeSlug", "shortTitle")})
            run_git(projects / "second", "commit", "-qam", "later")
            index_repo(projects / "second", "second")

    follow_for(monkeypatch, 4, follow.last_change(), change)
    assert capsys.readouterr().out.count("projects loaded: 3") == 1  # once, not at every look
    assert places(finder.find("first", "short title", names=["shortTitle"], scope="others"))[0] == (
        "second",
        "src/net.ts#shortTitle",
    )


def test_a_failed_look_does_not_stop_the_server(finder, monkeypatch, capsys):
    monkeypatch.setattr(functions, "_finder", finder)
    loads = iter([OSError("disk"), None])

    def load_projects():
        problem = next(loads)
        if problem:
            raise problem

    monkeypatch.setattr(follow, "load_projects", load_projects)
    follow_for(monkeypatch, 3, "something older")
    assert next(loads, "both used") == "both used" and "OSError: disk" in capsys.readouterr().err
