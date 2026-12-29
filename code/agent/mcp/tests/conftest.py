"""An agent that works in the project of the new client."""

import pytest

from agent.server import functions
from search.finder import Finder
from testing.indexing import index_repo
from testing.programs import ask_mcp, run_program, running_server
from testing.repos import make_repo
from testing.sample_repos.two_clients import NEW, OLD
from testing.stand_ins.fake_embedder import FakeEmbedder


@pytest.fixture
def new(own_home, tmp_path, monkeypatch):
    """The folder of the new project; the old client's project is indexed next to it."""
    for name, files in {"oldclient-web": OLD, "new": NEW}.items():
        index_repo(make_repo(tmp_path / name, files), name)
    finder = Finder(FakeEmbedder())
    finder.load(["oldclient-web", "new"])
    monkeypatch.setattr(functions, "_finder", finder)
    return tmp_path / "new"


@pytest.fixture
def ask(new, own_home):
    """Send calls to a real MCP server process that works in the new project; returns the texts."""
    with running_server() as port:
        settings = {"CODE_INDEX_PORT": str(port), "CODE_GRAPH_HOME": str(own_home)}

        def run(script, **options):
            return run_program(script, **options, **settings)

        def texts(*calls):
            return [answer["result"]["content"][0]["text"] for answer in ask_mcp(run, *calls, folder=new)]

        yield texts
