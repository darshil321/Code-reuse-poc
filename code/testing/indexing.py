"""Index a repo with the real steps. Only the model is replaced."""

import subprocess
import sys
from contextlib import contextmanager

import pytest

from commands import build
from commands.add import add
from indexing.vectors import make
from meaning import download, embedding
from settings import conf
from testing.stand_ins.fake_embedder import FakeEmbedder


@contextmanager
def index_home(home):
    """Keep config, databases and vectors under `home`, for this process and the scripts it starts."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CODE_GRAPH_HOME", str(home))
        patch.setattr(conf, "DATA", str(home))
        patch.setattr(conf, "P", str(home / "config.json"))
        yield


def index_repo(repo_root, name=None, failing=None):
    """graph.py add. `failing` names a step that breaks."""
    run_step = build.step

    def step(script, *arguments):
        if script == failing:
            raise subprocess.CalledProcessError(1, [sys.executable, "step.py", script])
        step_here(run_step, script, *arguments)

    with pytest.MonkeyPatch.context() as patch:
        use_fake_model(patch)
        patch.setattr(build, "step", step)
        add(str(repo_root), name)


def use_fake_model(patch):
    patch.setattr(embedding, "Embedder", FakeEmbedder)
    patch.setattr(download, "installed", lambda spec: True)


def step_here(run_step, name, *arguments):
    """The vectors are made in this process, where the model is replaced; everything else as always."""
    if name == "build_vectors":
        make.build(*arguments)
    else:
        run_step(name, *arguments)
