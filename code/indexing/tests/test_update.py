"""Indexing a changed project again: nobody can tell from the result."""

import os
import pickle
import sqlite3
import subprocess

import numpy as np
import pytest

from settings import conf
from testing.indexing import index_home, index_repo
from testing.repos import run_git
from testing.sample_repos.changing_shop import change


def content(name):
    """Everything the index says about a project, apart from the id of the run."""
    with sqlite3.connect(conf.db(name)) as connection:
        tables = {
            table: connection.execute(f"select * from {table}").fetchall()
            for table in ("repo", "component", "symbol", "edge")
        }
    with np.load(conf.vectors(name)) as stored:
        arrays = {key: stored[key].tolist() for key in stored.files if key != "build"}
    return tables, arrays


def test_an_update_gives_the_same_index_as_starting_over(shop_repo, tmp_path):
    with index_home(tmp_path / "updated"):
        index_repo(shop_repo, "shop")
        change(shop_repo)
        index_repo(shop_repo, "shop")
        updated = content("shop")
    with index_home(tmp_path / "fresh"):
        index_repo(shop_repo, "shop")
        assert content("shop") == updated
    names = {row[9] for row in updated[0]["symbol"]}
    assert {"wrapGift", "cartRow", "make_slug"} <= names and "withTimeout" not in names


@pytest.mark.parametrize("damaged", [b"", b"not a pickle", pickle.dumps({"files": []})])
def test_a_damaged_scan_or_vectors_file_only_costs_time(shop_repo, own_home, damaged):
    index_repo(shop_repo, "shop")
    before = content("shop")
    for file in (conf.scan("shop"), conf.vectors("shop")):
        with open(file, "wb") as handle:
            handle.write(damaged)
    index_repo(shop_repo, "shop")
    assert content("shop") == before


def test_a_repo_that_git_cannot_read_is_not_an_empty_project(shop_repo, own_home):
    tree = run_git(shop_repo, "rev-parse", "HEAD:src").strip()
    os.remove(shop_repo / ".git/objects" / tree[:2] / tree[2:])
    with pytest.raises(subprocess.CalledProcessError):
        index_repo(shop_repo, "shop")
    assert conf.load()["roots"] == {}
