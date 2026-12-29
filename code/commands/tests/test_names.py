"""Which names a project can have."""

import threading
import time

import pytest

from commands import build
from commands.add import add
from settings import conf
from testing.indexing import index_repo
from testing.repos import make_repo
from testing.sample_repos.small_repos import small_repo


def test_a_second_repo_with_the_same_folder_name_needs_its_own_name(own_home, tmp_path):
    first, second = (
        make_repo(tmp_path / side / "backend", {"a.ts": f"export function {side}() {{}}\n"}) for side in ("x", "y")
    )
    index_repo(first)
    with pytest.raises(SystemExit, match="already stands for"):
        index_repo(second)
    index_repo(second, "backend2")
    assert conf.load()["roots"] == {"backend": str(first.resolve()), "backend2": str(second.resolve())}


@pytest.mark.parametrize("name", ["../up", "a/b", "-x", ".."])
def test_a_repo_name_cannot_leave_the_folder(shop, name):
    with pytest.raises(SystemExit, match="cannot be used"):
        index_repo(shop[0], name)


def test_add_refuses_a_name_that_differs_only_in_case(register_only, tmp_path):
    add(str(small_repo(tmp_path / "x/shop", "x")))
    with pytest.raises(SystemExit, match="upper and lower case"):
        add(str(small_repo(tmp_path / "y/Shop", "y")))


def test_two_runs_for_one_project_wait_for_each_other(register_only, tmp_path, monkeypatch):
    root, running, most = str(small_repo(tmp_path / "shop", "x")), [], []

    def slow_build(name, sha):
        running.append(name)
        most.append(len(running))
        time.sleep(0.05)
        running.pop()

    monkeypatch.setattr(build, "build", slow_build)
    threads = [threading.Thread(target=add, args=(root,)) for _ in range(4)]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert most == [1] * 4 and conf.load()["preload"] == ["shop"]
