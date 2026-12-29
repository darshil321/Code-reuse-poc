"""What is sent to the shared index, and when others can see it."""

import pytest

from settings import conf
from settings.locks import write_config
from spanner.publishing import publish as publishing
from spanner.publishing.entries import take_out
from spanner.publishing.publish import publish_what_changed
from testing.indexing import index_repo
from testing.repos import run_git, write
from testing.sample_repos.three_projects import IP
from testing.shared_index import publish
from testing.stand_ins.spanner import FakeSpanner


def names(store, repo):
    return sorted(row["name"] for row in store.tables["functions"].values() if row["repo"] == repo)


def commit(root, files, name):
    write(root, files)
    run_git(root, "add", "-A")
    run_git(root, "commit", "-qm", "later")
    index_repo(root, name)


def test_a_second_time_nothing_is_sent(store):
    publish(store)
    assert store.written == [] and names(store, "first") == ["clientIp"]


def test_only_what_changed_is_sent(store, projects):
    more = f"// a comment that moves everything\n{IP}export function shortIp(ip: string) {{\n  return ip.trim();\n}}\n"
    commit(projects / "second", {"src/net.ts": IP.replace("??", "||"), "src/more.ts": more}, "second")
    publish(store)
    assert names(store, "second") == ["clientIp", "clientIp", "shortIp"]
    assert len({id_ for table, id_ in store.written if table == "functions"}) == 2  # not the one in net.ts


def test_what_is_gone_is_taken_out(store, projects):
    commit(projects / "second", {"src/net.ts": "export function other() {\n  return 2;\n}\n"}, "second")
    publish(store)
    assert names(store, "second") == ["other"]


def test_one_problem_does_not_hold_up_the_others(projects, monkeypatch):
    works, store = publishing.functions_of, FakeSpanner()
    monkeypatch.setattr(publishing, "functions_of", lambda repo: 1 / 0 if repo == "first" else works(repo))
    (problem,) = publish_what_changed(store, store)
    assert problem.startswith("first: ") and {name for name in store.entries if store.entries[name]["build"]} == {
        "second",
        "third",
    }


def test_a_name_that_stands_for_another_repo_is_refused(store):
    config = conf.load()
    write_config({**config, "origins": {**config["origins"], "first": "github.com/other/first"}})
    store.entries["first"]["build"] = "older"
    (problem,) = publish_what_changed(store, store)
    assert "index yours under another name" in problem and names(store, "first") == ["clientIp"]


def test_take_out_leaves_the_other_projects(store):
    take_out(store, store, "first")
    assert store.entries.keys() == {"second", "third"} and names(store, "first") == []
    assert names(store, "second") == ["clientIp"]
    with pytest.raises(conf.UnknownRepo):
        take_out(store, store, "first")
