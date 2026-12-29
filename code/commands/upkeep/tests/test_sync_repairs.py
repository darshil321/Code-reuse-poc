"""An index that cannot be used is made again."""

import shutil

import numpy as np
import pytest

from commands.upkeep.sync import sync
from indexed.state import indexed_commit
from settings import conf, version
from testing.sample_repos.small_repos import small_repo
from testing.stand_ins.fake_embedder import FakeEmbedder


def vectors_of(dbs, **changed):
    """The same file, as another run or another model would have written it."""
    with np.load(dbs / "shop.vectors.npz") as stored:
        content = {**stored, **changed}
    np.savez(dbs / "shop.vectors.npz", **content)


@pytest.mark.parametrize(
    "damage",
    [
        lambda dbs: vectors_of(dbs, build="an earlier run"),
        lambda dbs: vectors_of(dbs, model="another model"),
        lambda dbs: (dbs / "shop.vectors.npz").unlink(),
        lambda dbs: (dbs / "shop.vectors.npz").write_bytes(b""),
        lambda dbs: (dbs / "shop.vectors.npz").write_bytes(b"PK half a file"),
        lambda dbs: (dbs / "shop.db").write_bytes(b"not a database, but long enough to be read as one" * 100),
    ],
)
def test_sync_repairs_an_index_that_cannot_be_loaded(pipeline, tmp_path, capsys, damage):
    small_repo(tmp_path / "all/shop", "x")
    sync(str(tmp_path / "all"))
    damage(pipeline / "dbs")
    assert sync(str(tmp_path / "all")) == []
    assert "1 indexed" in capsys.readouterr().out.splitlines()[-1]
    assert indexed_commit("shop", FakeEmbedder.name)


def test_an_updated_tool_indexes_everything_again(pipeline, tmp_path, monkeypatch, capsys):
    """Also when the tool is updated while it runs: `watch` is one process for weeks."""
    small_repo(tmp_path / "all/shop", "x")
    sync(str(tmp_path / "all"))
    here = tmp_path / "code"
    shutil.copytree(conf.HERE, here, ignore=shutil.ignore_patterns("models", "__pycache__", "*.pkl", "*.db", "*.npz"))
    monkeypatch.setattr(conf, "HERE", str(here))
    sync(str(tmp_path / "all"))
    assert "0 indexed, 1 already" in capsys.readouterr().out
    (here / "parse/extract.py").write_text((here / "parse/extract.py").read_text() + "# new\n")
    sync(str(tmp_path / "all"))
    assert "1 indexed" in capsys.readouterr().out
    monkeypatch.undo()
    version.look_again()
