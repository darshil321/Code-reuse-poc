"""Files that do not belong together are refused."""

import shutil

import numpy as np
import pytest

from indexed import arrays, project
from indexed.arrays import IndexOutdated, load_arrays
from indexed.words.word_arrays import word_arrays
from testing.stand_ins.fake_embedder import FakeEmbedder


def test_vectors_of_another_run_are_refused(finder, tmp_path):
    index = finder.index("shop")
    stored = {
        **word_arrays([{**row, "idents": ""} for row in index.rows]),
        "ids": np.array([row["id"] for row in index.rows]),
        "about": np.zeros((len(index.rows), 2)),
        "code": np.zeros((len(index.rows), 2)),
    }
    with pytest.raises(IndexOutdated, match="missing"):
        load_arrays(str(tmp_path / "none.npz"), index.rows, FakeEmbedder.name, "run1")
    np.savez(tmp_path / "v.npz", build="run1", model=FakeEmbedder.name, **stored)
    assert load_arrays(str(tmp_path / "v.npz"), index.rows, FakeEmbedder.name, "run1")["about"].shape == (
        len(index.rows),
        2,
    )
    for rows, model, run in (
        (index.rows, FakeEmbedder.name, "run2"),
        (index.rows, "other", "run1"),
        (index.rows[1:], FakeEmbedder.name, "run1"),
    ):
        with pytest.raises(IndexOutdated, match="does not belong"):
            load_arrays(str(tmp_path / "v.npz"), rows, model, run)


def test_an_index_of_the_old_version_is_refused(shop, monkeypatch):
    monkeypatch.setattr(project, "SCHEMA_VERSION", 99)
    with pytest.raises(arrays.IndexOutdated, match="graph.py add"):
        project.Project("shop", FakeEmbedder.name)


def test_the_index_of_another_project_is_refused(projects, own_home):
    for ending in (".db", ".vectors.npz"):
        shutil.copy(own_home / f"dbs/first{ending}", own_home / f"dbs/second{ending}")
    with pytest.raises(IndexOutdated, match="belongs to first"):
        project.Project("second", FakeEmbedder.name)
