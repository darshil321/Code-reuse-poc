"""A run that fails neither hides nor shows a project."""

import subprocess

import pytest

from commands import build
from commands.add import add
from commands.privacy import set_private
from commands.upkeep.sync import sync
from settings import conf
from testing.repos import run_git
from testing.sample_repos.small_repos import SECRET, shown, small_repo


def test_a_failed_add_leaves_the_private_list_as_it_was(register_only, tmp_path, monkeypatch):
    root = small_repo(tmp_path / "one", "x", SECRET)
    add(str(root), "secret")
    add(str(small_repo(tmp_path / "open", "y")))
    set_private("secret", True)

    def fail(*arguments):
        assert "open" in conf.private()  # it would be this repo's code from here on
        raise subprocess.CalledProcessError(1, ["python", "scan.py"])

    monkeypatch.setattr(build, "build", fail)
    with pytest.raises(subprocess.CalledProcessError):
        add(str(root), "open")
    assert shown() == {"open"} and conf.root("open") == str((tmp_path / "open").resolve())


def test_a_failed_add_does_not_hide_the_project_that_had_the_name(register_only, tmp_path, monkeypatch):
    open_one = small_repo(tmp_path / "open", "y", "git@github.com:acme/open.git")
    add(str(small_repo(tmp_path / "one", "x", SECRET)), "secret")
    add(str(open_one))
    set_private("secret", True)
    before = conf.load()["private"]
    with monkeypatch.context() as patch:
        patch.setattr(build, "build", lambda *arguments: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            add(str(tmp_path / "one"), "open")
    assert conf.load()["private"] == before
    run_git(open_one, "commit", "--allow-empty", "-qm", "later")
    sync(str(tmp_path / "open"))
    assert shown() == {"open"}


def test_a_project_made_private_during_a_run_that_fails_stays_private(register_only, tmp_path, monkeypatch):
    """The other order of the same: somebody else asks for it while the index is being made."""
    root = small_repo(tmp_path / "one", "x", SECRET)
    add(str(root), "secret")

    def fail(*arguments):
        set_private("secret", True)
        raise subprocess.CalledProcessError(1, ["python", "scan.py"])

    with monkeypatch.context() as patch:
        patch.setattr(build, "build", fail)
        with pytest.raises(subprocess.CalledProcessError):
            add(str(root), "secret")
    assert shown() == set()
    add(str(root), "again")
    assert shown() == set()
