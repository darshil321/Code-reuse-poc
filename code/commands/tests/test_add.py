"""Adding a repo, and what stays when that fails."""

import subprocess

import pytest

from search.finder import Finder
from settings import conf
from testing.indexing import index_repo
from testing.repos import make_repo, run_git, write
from testing.stand_ins.fake_embedder import FakeEmbedder


@pytest.mark.parametrize("failing", ["scan", "build_db", "build_vectors"])
def test_a_failed_reindex_keeps_the_old_index(own_home, tmp_path, failing):
    root = make_repo(tmp_path / "repo", {"a.ts": "export function loadOrders() {\n  return 1;\n}\n"})
    index_repo(root, "r")
    write(root, {"a.ts": "export function retryPayment() {\n  return 2;\n}\n"})
    run_git(root, "commit", "-qam", "second")
    with pytest.raises(subprocess.CalledProcessError):
        index_repo(root, "r", failing=failing)
    assert symbols(Finder(FakeEmbedder()).find("r", "load orders")) == ["a.ts#loadOrders"]
    assert not list(own_home.rglob("*.part*"))
    index_repo(root, "r")
    assert symbols(Finder(FakeEmbedder()).find("r", "retry payment")) == ["a.ts#retryPayment"]


def test_a_first_index_that_fails_leaves_no_trace(own_home, tmp_path):
    root = make_repo(tmp_path / "repo", {"a.ts": "export function a() {}\n"})
    with pytest.raises(subprocess.CalledProcessError):
        index_repo(root, "r", failing="build_db")
    assert conf.load()["roots"] == {} and conf.load()["preload"] == []


def symbols(results):
    return [result["symbol"] for result in results]
