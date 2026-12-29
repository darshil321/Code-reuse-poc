"""Vectors are made once, and again when the model or this tool changed."""

from indexed.state import indexed_commit
from indexing.vectors import make
from meaning import embedding
from meaning.specs import EMBEDDER
from settings import conf, version
from testing.indexing import index_repo
from testing.sample_repos.changing_shop import change
from testing.stand_ins.fake_embedder import FakeEmbedder


def vectors_made(home, monkeypatch):
    """How many vectors indexing "shop" again would make."""
    monkeypatch.setattr(embedding, "Embedder", FakeEmbedder)
    return make.build("shop", conf.db("shop"), str(home / "again.npz"))[1]


def test_a_new_version_of_this_tool_makes_everything_again(shop_repo, own_home, monkeypatch):
    index_repo(shop_repo, "shop")
    assert indexed_commit("shop", EMBEDDER.name) and vectors_made(own_home, monkeypatch) == 0
    index_repo(shop_repo, "shop")
    monkeypatch.setattr(version, "maker", lambda: "a newer one")
    assert indexed_commit("shop", EMBEDDER.name) is None
    assert vectors_made(own_home, monkeypatch) > 0


def test_vectors_of_another_model_are_not_kept(shop_repo, own_home, monkeypatch):
    class Other(FakeEmbedder):
        name = "another-model"

    index_repo(shop_repo, "shop")
    monkeypatch.setattr(embedding, "Embedder", Other)
    functions, made = make.build("shop", conf.db("shop"), str(own_home / "again.npz"))
    assert made == functions


def test_unchanged_functions_keep_their_vectors(shop_repo, own_home, monkeypatch):
    index_repo(shop_repo, "shop")
    change(shop_repo)
    index_repo(shop_repo, "shop")
    assert vectors_made(own_home, monkeypatch) == 0
