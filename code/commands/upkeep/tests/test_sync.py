"""What a second run does."""

import subprocess
import threading
import time

from commands.add import add
from commands.upkeep import sync
from projects import names
from search.finder import Finder
from settings import conf
from testing.repos import run_git, write
from testing.sample_repos.small_repos import ONE_FUNCTION, small_repo
from testing.stand_ins.fake_embedder import FakeEmbedder


def test_sync_indexes_what_changed_and_nothing_else(pipeline, tmp_path, capsys):
    first, _ = small_repo(tmp_path / "all/first", "first"), small_repo(tmp_path / "all/second", "second")
    (tmp_path / "all/empty").mkdir()
    run_git(tmp_path / "all/empty", "init", "-q")
    problems = sync.sync(str(tmp_path / "all"))
    assert len(problems) == 1 and "empty" in problems[0]
    assert "2 indexed" in capsys.readouterr().out and set(conf.load()["preload"]) == {"first", "second"}
    write(first, {"a.ts": ONE_FUNCTION.format("changed")})
    run_git(first, "commit", "-qam", "later")
    sync.sync(str(tmp_path / "all"))
    assert "1 indexed" in capsys.readouterr().out


def test_sync_follows_the_main_branch_not_the_one_checked_out(pipeline, tmp_path):
    team = small_repo(tmp_path / "team", "shared")
    subprocess.run(["git", "clone", "-q", str(team), str(tmp_path / "work/shop")], check=True)
    mine = tmp_path / "work/shop"
    run_git(mine, "checkout", "-qb", "feature")
    write(mine, {"a.ts": ONE_FUNCTION.format("unfinished")})
    run_git(mine, "commit", "-qam", "mine")
    assert sync.sync(str(tmp_path / "work")) == []
    (name,) = conf.load()["roots"]
    finder = Finder(FakeEmbedder())
    assert [hit["symbol"] for hit in finder.find(name, "x", names=["shared", "unfinished"])] == ["a.ts#shared"]
    assert finder.status(name)["commits_behind"] == 0


def test_an_address_that_is_not_text_does_not_stop_the_others(pipeline, tmp_path, capsys):
    odd = small_repo(tmp_path / "all/odd", "x", "https://github.com/acme/ADDRESS")
    settings = odd / ".git/config"
    settings.write_bytes(settings.read_bytes().replace(b"ADDRESS", b"\xff\xfe"))
    small_repo(tmp_path / "all/good", "y")
    assert sync.sync(str(tmp_path / "all")) == [] and "2 indexed" in capsys.readouterr().out


def test_an_add_during_a_sync_waits_and_takes_nobodys_place(register_only, tmp_path, monkeypatch, capfd):
    small_repo(tmp_path / "all/api", "x", "git@github.com:one/api.git")
    late = small_repo(tmp_path / "other/api", "y", "git@github.com:two/api.git")
    chosen, problems, choose = threading.Event(), [], names.choose

    def slow_choice(*arguments):
        names = choose(*arguments)
        chosen.set()
        time.sleep(0.5)
        return names

    def add_late():
        chosen.wait()
        try:
            add(str(late))
        except SystemExit as problem:
            problems.append(str(problem))

    monkeypatch.setattr(sync, "choose", slow_choice)
    thread = threading.Thread(target=add_late)
    thread.start()
    sync.sync(str(tmp_path / "all"))
    thread.join()
    assert "already stands for" in problems[0] and "waiting for another" in capfd.readouterr().out
    assert conf.load()["origins"] == {"api": "github.com/one/api"}
