"""The mark of a private project stays with its repository."""

import pytest

from commands.add import add
from commands.privacy import set_private
from commands.remove import remove
from commands.upkeep.sync import sync
from settings import conf
from testing.repos import run_git
from testing.sample_repos.small_repos import SECRET, shown, small_repo


def test_private_and_share(register_only, tmp_path):
    add(str(small_repo(tmp_path / "secret", "x")))
    set_private("secret", True)
    assert conf.private() == {"secret"}
    set_private("secret", False)
    assert conf.private() == frozenset()
    with pytest.raises(conf.UnknownRepo):
        set_private("nope", True)


def test_a_private_project_stays_private_when_its_name_goes_to_another_repo(register_only, tmp_path):
    first, other = (
        small_repo(tmp_path / "a/backend", "x", SECRET),
        small_repo(tmp_path / "o/backend", "y", "git@github.com:o/backend.git"),
    )
    add(str(first))
    set_private("backend", True)
    remove("backend")
    add(str(other))
    add(str(first), "again")
    assert shown() == set()
    set_private("backend", False)  # says something about the repo that has the name now, not about the first one
    assert shown() == {"backend"} and conf.private() == {"again"}


def test_a_private_project_stays_private_when_folders_are_swapped(register_only, tmp_path):
    folder = tmp_path / "p"
    small_repo(folder / "app", "x", SECRET)
    sync(str(folder))
    (name,) = conf.load()["roots"]
    set_private(name, True)
    (folder / "app").rename(folder / "app-old")
    small_repo(folder / "app", "y", "git@github.com:o/app.git")
    for _ in range(2):
        assert sync(str(folder)) == []
        assert conf.load()["roots"] == {
            name: str((folder / "app-old").resolve()),
            "app": str((folder / "app").resolve()),
        }
        assert shown() == {"app"}


def test_a_shared_project_does_not_turn_private_again_when_it_moves(register_only, tmp_path):
    root = small_repo(tmp_path / "one", "x", SECRET)
    add(str(root))
    set_private("one", True)
    for version in ("v2", "v3"):
        run_git(root, "remote", "set-url", "origin", f"git@github.com:acme/{version}.git")
        add(str(root))
        assert ("one" in shown()) == (version == "v3")
        set_private("one", False)
        assert shown() == {"one"}
