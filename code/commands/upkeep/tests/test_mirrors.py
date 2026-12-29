"""Copies that were damaged, locked or are in the way."""

import os
import shutil

from commands.upkeep.sync import sync
from indexed.state import indexed_commit
from projects import git, mirror
from settings import conf
from testing.repos import head, run_git, write
from testing.sample_repos.small_repos import ONE_FUNCTION, small_repo
from testing.stand_ins.fake_embedder import FakeEmbedder
from testing.stand_ins.github import page


def test_a_mirror_recovers_from_a_git_that_was_killed(pipeline, tmp_path, github):
    team = small_repo(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    assert sync(organisation="acme") == []
    mirror, branch = conf.root("shop"), run_git(team, "symbolic-ref", "HEAD").strip()
    for lock in ("shallow.lock", "packed-refs.lock", "HEAD.lock", f"{branch}.lock"):
        write(tmp_path, {os.path.relpath(os.path.join(mirror, lock), tmp_path): ""})
    write(team, {"a.ts": ONE_FUNCTION.format("later")})
    run_git(team, "commit", "-qam", "later")
    github.write_text(page("acme", {"shop": head(team)}))
    assert sync(organisation="acme") == [] and indexed_commit("shop", FakeEmbedder.name) == head(team)


def test_a_mirror_that_was_deleted_or_damaged_is_cloned_again(pipeline, tmp_path, github):
    team = small_repo(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    assert sync(organisation="acme") == []
    mirror = conf.root("shop")
    for damage in (
        lambda: shutil.rmtree(mirror),
        lambda: os.remove(os.path.join(mirror, "HEAD")),
        lambda: shutil.rmtree(os.path.join(mirror, "refs")),
    ):
        damage()
        write(team, {"a.ts": ONE_FUNCTION.format("later")})
        run_git(team, "commit", "--allow-empty", "-qam", "later")
        github.write_text(page("acme", {"shop": head(team)}))
        assert sync(organisation="acme") == [] and git.newest(mirror, "HEAD") == head(team)
    shutil.rmtree(mirror)
    assert sync(organisation="acme") == [] and git.newest(mirror, "HEAD") == head(team)  # without a new commit


def test_a_folder_that_somebody_else_put_there_is_not_deleted(register_only, tmp_path, github):
    team = small_repo(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    notes = register_only / "repos/acme/shop.git"
    write(notes, {"notes.txt": "mine"})
    (problem,) = sync(organisation="acme")
    assert "Move it away" in problem and (notes / "notes.txt").read_text() == "mine"


def test_a_mirror_with_many_packs_is_tidied(register_only, tmp_path, monkeypatch, github):
    team = small_repo(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    sync(organisation="acme")
    monkeypatch.setattr(mirror, "MANY_PACKS", 3)
    counts = []
    for i in range(6):
        write(team, {"a.ts": ONE_FUNCTION.format(f"later{i}")})
        run_git(team, "commit", "-qam", "later")
        mirror.mirror("acme/shop", head(team))
        counts.append(
            len(
                [file for file in os.listdir(os.path.join(conf.root("shop"), "objects/pack")) if file.endswith(".pack")]
            )
        )
    assert counts == [1, 2, 3, 1, 2, 3] and git.newest(conf.root("shop"), "HEAD") == head(team)
