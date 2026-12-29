"""Which repos are found, and under which names."""

import os

from commands.upkeep.sync import sync
from projects.discover import repos_under
from projects.names import choose
from settings import conf
from testing.repos import run_git
from testing.sample_repos.small_repos import small_repo


def test_finds_each_project_once(tmp_path):
    small_repo(tmp_path / "shop", "a", "git@github.com:acme/shop.git")
    small_repo(tmp_path / "shop-again", "b", "https://github.com/acme/shop")
    small_repo(tmp_path / "other/shop", "c", "https://github.com/rival/shop")
    small_repo(tmp_path / "shop/inner", "d")
    small_repo(tmp_path / "shop/node_modules/dep", "e")
    run_git(tmp_path / "shop", "worktree", "add", "-q", str(tmp_path / "shop-branch"))
    found, nothing = list(repos_under(str(tmp_path))), {"roots": {}, "preload": []}
    assert list(choose(found, nothing, owner="Rival")) == ["shop"]
    top = os.path.realpath(tmp_path)
    assert {name: os.path.relpath(root, top) for name, root in choose(found, nothing).items()} == {
        "shop": "other/shop",
        "acme-shop": "shop",
        "inner": "shop/inner",
    }


def test_names_that_differ_only_in_case_are_two_names(tmp_path):
    roots = [
        str(small_repo(tmp_path / str(i), "x", f"https://github.com/{owner}/{name}"))
        for i, (owner, name) in enumerate((("a", "Core"), ("b", "core"), ("b.x", "core"), ("b-x", "core")))
    ]
    names = list(choose(roots, {"roots": {}, "preload": []}))
    assert names == ["core", "b-core", "b.x-core", "b-x-core"]
    assert list(choose(roots[:1], {"roots": {"CORE": "/elsewhere"}, "preload": []})) == ["a-core"]


def test_repos_with_the_same_folder_name_keep_their_own_index(pipeline, tmp_path, capsys):
    for client in "xyz":
        small_repo(tmp_path / f"all/{client}/backend", f"from{client.upper()}")
    assert sync(str(tmp_path / "all")) == []
    first = conf.load()
    assert len(first["roots"]) == 3 and "3 indexed" in capsys.readouterr().out
    assert sync(str(tmp_path / "all")) == []
    assert "0 indexed, 3 already up to date" in capsys.readouterr().out and conf.load() == first
