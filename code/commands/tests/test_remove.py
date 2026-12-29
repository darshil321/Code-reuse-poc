"""Forgetting a project."""

import pytest

from commands.add import add
from commands.privacy import set_private
from commands.remove import remove
from commands.upkeep.sync import sync
from projects.discover import project_at
from settings import conf
from testing.sample_repos.small_repos import SECRET, shown, small_repo


@pytest.mark.parametrize("address", [None, SECRET])
def test_remove_forgets_a_project_but_not_that_it_was_private(pipeline, tmp_path, address):
    root = small_repo(tmp_path / "all/one", "x", address)
    add(str(root), "vault")
    set_private("vault", True)
    remove("vault")
    assert conf.load()["roots"] == conf.load()["origins"] == {} and conf.load()["preload"] == []
    assert (
        not [file for folder in ("dbs", "scans") for file in (pipeline / folder).iterdir()] and (root / "a.ts").exists()
    )
    assert project_at(str(root)) is None
    sync(str(tmp_path / "all"))
    assert len(conf.load()["roots"]) == 1 and shown() == set()
    remove(*conf.load()["roots"])
    set_private("vault", False)  # possible while it is not indexed
    sync(str(tmp_path / "all"))
    assert len(shown()) == 1
    with pytest.raises(conf.UnknownRepo):
        remove("nope")


def test_remove_never_deletes_a_clone_that_somebody_else_made(register_only, tmp_path):
    root = small_repo(register_only / "repos/mine", "x")
    add(str(root))
    remove("mine")
    assert (root / "a.ts").exists() and (root / ".git").exists()
