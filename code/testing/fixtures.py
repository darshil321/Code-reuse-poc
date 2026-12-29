"""What tests can ask for by name."""

import pytest

from commands import build
from search.finder import Finder
from testing.indexing import index_home, index_repo, step_here, use_fake_model
from testing.repos import make_repo
from testing.sample_repos.shop import FILES
from testing.sample_repos.three_projects import THREE
from testing.stand_ins.fake_embedder import FakeEmbedder
from testing.stand_ins.github import fake_github


@pytest.fixture(scope="session")
def shop(tmp_path_factory):
    """(repo folder, home of the index)"""
    root, home = make_repo(tmp_path_factory.mktemp("shop"), FILES), tmp_path_factory.mktemp("home")
    with index_home(home):
        index_repo(root, "shop")
        yield root, home


@pytest.fixture
def own_home(tmp_path):
    """An empty home for a test that indexes something itself. The folder does not exist yet."""
    with index_home(tmp_path / "home"):
        yield tmp_path / "home"


@pytest.fixture
def finder(shop):
    return Finder(embedder=FakeEmbedder())


@pytest.fixture
def shop_repo(tmp_path):
    return make_repo(tmp_path / "shop", FILES)


@pytest.fixture
def pipeline(own_home, monkeypatch):
    """Commands with the real steps and the stand-in for the model."""
    run_step = build.step
    use_fake_model(monkeypatch)
    monkeypatch.setattr(build, "step", lambda name, *rest: step_here(run_step, name, *rest))
    return own_home


@pytest.fixture
def register_only(own_home, monkeypatch):
    """Commands without reading any code, for what depends only on names, folders and addresses."""
    use_fake_model(monkeypatch)
    monkeypatch.setattr(build, "build", lambda name, sha: None)
    return own_home


@pytest.fixture
def github(tmp_path, monkeypatch):
    return fake_github(tmp_path, monkeypatch)


@pytest.fixture
def projects(own_home, tmp_path):
    """The folder of three indexed projects."""
    for name, files in THREE.items():
        index_repo(make_repo(tmp_path / name, files), name)
    return tmp_path


@pytest.fixture
def finder_of_three(projects):
    made = Finder(FakeEmbedder())
    assert made.load(list(THREE)) == {}
    return made
