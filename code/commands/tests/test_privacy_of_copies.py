"""Every clone of a private repository is private."""

import subprocess

import pytest

from commands.add import add
from commands.privacy import set_private
from commands.upkeep.sync import sync
from search.index import Index
from settings import conf
from testing.repos import run_git, write
from testing.sample_repos.small_repos import ONE_FUNCTION, SECRET, shown, small_repo


def test_a_private_project_does_not_come_back_through_a_second_clone(register_only, tmp_path):
    from types import SimpleNamespace

    add(str(small_repo(tmp_path / "one", "x", SECRET)), "secret")
    set_private("secret", True)
    second = small_repo(tmp_path / "all/clone", "x", SECRET)
    small_repo(tmp_path / "all/open", "y")
    sync(str(tmp_path / "all"))
    assert set(conf.load()["roots"]) == {"secret", "open"}
    add(str(second), "again")
    assert shown() == {"open"}
    index = SimpleNamespace(projects=["secret", "again", "open"])
    assert Index.others(index, "open") == [] and Index.others(index, "secret") == ["open"]
    set_private("again", False)
    assert shown() == {"secret", "again", "open"} and Index.others(index, "secret") == [
        "open"
    ]  # its own copy is not another project


@pytest.mark.parametrize("address", [None, SECRET])
def test_a_private_project_stays_private_under_a_new_address(register_only, tmp_path, address):
    """Renamed on GitHub, or a clone of a repo that has no address itself."""
    root = small_repo(tmp_path / "one", "x", address)
    add(str(root), "secret")
    set_private("secret", True)
    subprocess.run(["git", "clone", "-q", str(root), str(tmp_path / "all/new")], check=True)
    write(tmp_path / "all/new", {"b.ts": ONE_FUNCTION.format("later")})
    run_git(tmp_path / "all/new", "add", "-A")
    run_git(tmp_path / "all/new", "commit", "-qm", "later")
    run_git(tmp_path / "all/new", "remote", "set-url", "origin", "git@github.com:acme/secret-v2.git")
    assert sync(str(tmp_path / "all")) == []
    assert set(conf.load()["roots"]) == {"secret", "secret-v2"} == conf.private()
    set_private("secret-v2", False)
    assert shown() == {"secret-v2"}
    sync(str(tmp_path / "all"))
    add(str(root), "secret")
    assert shown() == {"secret-v2"}
    set_private("secret", False)
    assert conf.private() == frozenset() and conf.load()["private"] == []


def test_making_a_project_private_covers_the_copies_that_are_there(register_only, tmp_path):
    root = small_repo(tmp_path / "a", "x")
    add(str(root))
    subprocess.run(["git", "clone", "-q", str(root), str(tmp_path / "c")], check=True)
    run_git(tmp_path / "c", "remote", "set-url", "origin", SECRET)
    add(str(tmp_path / "c"))
    add(str(small_repo(tmp_path / "b", "x", SECRET)))  # the same address as c, nothing in common with a
    add(str(small_repo(tmp_path / "open", "y")))
    set_private("a", True)
    assert shown() == {"open"}
