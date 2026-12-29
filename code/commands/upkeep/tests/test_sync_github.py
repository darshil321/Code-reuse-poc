"""Repos of a GitHub organisation."""

import os
import subprocess

from commands import remove
from commands.upkeep.sync import sync
from indexed.state import indexed_commit
from projects import git
from projects.discover import checkout
from settings import conf
from testing.repos import head, run_git, write
from testing.sample_repos.small_repos import ONE_FUNCTION, small_repo
from testing.stand_ins.fake_embedder import FakeEmbedder
from testing.stand_ins.github import page


def test_sync_from_github_mirrors_and_updates(pipeline, tmp_path, monkeypatch, capsys, github):
    team = small_repo(tmp_path / "acme/shop", "first")

    def answer():
        github.write_text(page("acme", {"shop": head(team), "new": None}, more=True) + page("acme", {"gone": "0" * 40}))

    answer()
    problems = sync(organisation="acme")
    assert len(problems) == 1 and "acme/gone" in problems[0]
    assert checkout("shop", str(tmp_path)) is None  # a mirror has no files to edit
    clone = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", conf.root("shop"), str(clone)], check=True)
    run_git(clone, "remote", "set-url", "origin", git.ask(conf.root("shop"), "remote", "get-url", "origin"))
    assert checkout("shop", str(clone)) == os.path.realpath(clone)
    before = indexed_commit("shop", FakeEmbedder.name)
    write(team, {"a.ts": ONE_FUNCTION.format("second")})
    run_git(team, "commit", "-qam", "later")
    answer()
    sync(organisation="acme")
    assert indexed_commit("shop", FakeEmbedder.name) == run_git(team, "rev-parse", "HEAD").strip() != before
    mirror = conf.root("shop")
    assert "not in acme any more" not in capsys.readouterr().out
    monkeypatch.setattr("projects.github.github_heads", lambda organisation: {})
    sync(organisation="Acme")
    assert "graph.py remove shop" in capsys.readouterr().out
    remove.remove("shop")
    assert not os.path.exists(mirror) and (team / "a.ts").exists()


def test_only_repos_with_new_commits_are_fetched(pipeline, tmp_path, monkeypatch, github):
    teams = {name: small_repo(tmp_path / f"acme/{name}", name) for name in ("one", "two", "three")}
    github.write_text(page("acme", {name: head(root) for name, root in teams.items()}))
    assert sync(organisation="acme") == []
    write(teams["two"], {"a.ts": ONE_FUNCTION.format("later")})
    run_git(teams["two"], "commit", "-qam", "later")
    github.write_text(page("acme", {name: head(root) for name, root in teams.items()}))
    commands, run = [], git.run
    monkeypatch.setattr(git, "run", lambda command, timeout=None: commands.append(command) or run(command, timeout))
    assert sync(organisation="acme") == []
    assert [command[2] for command in commands if "fetch" in command] == [conf.root("two")]
    assert not [command for command in commands if conf.root("one") in command]  # nothing is asked about the others
    assert git.newest(conf.root("two"), "HEAD") == head(teams["two"])
