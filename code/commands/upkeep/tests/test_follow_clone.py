"""The user's own clone instead of the shared branch."""

import os
import subprocess

import pytest

from commands import build
from commands.follow import follow, unfollow
from commands.remove import remove
from commands.upkeep import refresh
from commands.upkeep.look import look
from commands.upkeep.sync import sync
from projects import git
from settings import conf
from testing.repos import head, run_git, write
from testing.sample_repos.small_repos import ONE_FUNCTION, small_repo
from testing.stand_ins.github import page


def test_following_the_own_clone_until_it_is_undone(register_only, tmp_path, github):
    team = small_repo(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    sync(organisation="acme")
    mirror, clone = conf.root("shop"), tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(team), str(clone)], check=True)
    run_git(clone, "checkout", "-qb", "idea")
    write(clone, {"a.ts": ONE_FUNCTION.format("unmerged")})
    run_git(clone, "commit", "-qam", "idea")
    follow(str(clone))
    assert (conf.root("shop"), conf.branch("shop"), conf.followed()) == (os.path.realpath(clone), "HEAD", {"shop"})
    sync(organisation="acme")
    sync(str(tmp_path))
    assert (conf.root("shop"), conf.branch("shop")) == (os.path.realpath(clone), "HEAD")
    unfollow("shop")
    assert conf.branch("shop") == "origin/HEAD" and not conf.followed()
    sync(organisation="acme")
    assert conf.root("shop") == mirror
    follow(str(clone))
    remove("shop")
    assert not conf.followed() and clone.exists()
    with pytest.raises(git.SyncError):
        follow(str(tmp_path / "bin"))


def test_a_followed_clone_counts_wherever_it_is(register_only, tmp_path, monkeypatch):
    clone, built = small_repo(tmp_path / "elsewhere/shop", "x"), []
    small_repo(tmp_path / "all/other", "y")
    follow(str(clone))
    monkeypatch.setattr(build, "build", lambda name, sha: built.append((name, sha)))
    monkeypatch.setattr(refresh, "indexed_commit", lambda name, model: "old")
    before = look(str(tmp_path / "all"))
    write(clone, {"a.ts": ONE_FUNCTION.format("later")})
    run_git(clone, "commit", "-qam", "later")
    assert look(str(tmp_path / "all")) != before
    assert sync(str(tmp_path / "all"), owner="nobody") == [] and built == [("shop", head(clone))]
