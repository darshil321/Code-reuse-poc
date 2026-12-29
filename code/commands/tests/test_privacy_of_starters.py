"""Projects that began as the same one."""

import subprocess

import pytest

from commands.add import add
from commands.privacy import set_private
from settings import conf
from testing.repos import run_git, write
from testing.sample_repos.small_repos import ONE_FUNCTION, shown, small_repo


def from_starter(starter, folder, name, pushed):
    """A client project that began as a clone of a starter."""
    remote = folder / f"{name}.git"
    subprocess.run(["git", "clone", "-q", str(starter), str(folder / name)], check=True)
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    write(folder / name, {"b.ts": ONE_FUNCTION.format(name)})
    run_git(folder / name, "add", "-A")
    run_git(folder / name, "commit", "-qm", name)
    run_git(folder / name, "remote", "set-url", "origin", str(remote))
    if pushed:
        run_git(folder / name, "push", "-q", "origin", "HEAD")
    run_git(folder / name, "remote", "set-url", "origin", f"git@github.com:acme/{name}.git")
    add(str(folder / name))


@pytest.mark.parametrize("pushed", [True, False])
def test_projects_that_began_as_the_same_starter_can_be_told_apart(register_only, tmp_path, pushed):
    starter = small_repo(tmp_path / "starter", "x")
    for name in ("one", "two"):
        from_starter(starter, tmp_path, name, pushed)
    add(str(starter))
    set_private("one", True)
    assert "one" not in shown()
    if not pushed:  # all that is known of `one` is the starter's commit, so better hide too much
        assert shown() == set()
        set_private("two", False)
        set_private("starter", False)
    assert shown() == {"two", "starter"} and conf.private() == {"one"}
    add(str(tmp_path / "two"))
    assert shown() == {"two", "starter"}
