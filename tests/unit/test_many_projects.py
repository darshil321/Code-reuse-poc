"""One search over many projects: what is found where, what stays private, and what happens when one changes."""
import shutil
import threading
import time
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import FakeEmbedder, add, git, make_repo, write

IP = """/** The visitor's real address, behind a proxy. */
export function clientIp(request: Request): string {
  return request.headers.get('x-forwarded-for') ?? '';
}
"""
SLUG = "export function makeSlug(title: string) {\n  return title.toLowerCase();\n}\n"
QUESTION = {"todo": "log the visitor address", "names": ["clientIp", "getClientIp"], "phrases": ["real address behind a proxy"]}


@pytest.fixture
def projects(own_home, tmp_path):
    """Two projects that read the address, one that does not."""
    for name, files in {"first": {"lib/ip.ts": IP}, "second": {"src/net.ts": IP.replace("??", "||")}, "third": {"slug.ts": SLUG}}.items():
        add(make_repo(tmp_path / name, files), name)
    return tmp_path


@pytest.fixture
def finder(projects):
    from finder import Finder

    made = Finder(FakeEmbedder())
    assert made.load(["first", "second", "third"]) == {}
    return made


def places(results):
    return [(result["project"], result["symbol"]) for result in results]


def test_the_own_project_and_the_others_are_searched_apart(finder):
    assert places(finder.find("first", **QUESTION)) == [("first", "lib/ip.ts#clientIp")]
    assert places(finder.find("first", **QUESTION, scope="others")) == [("second", "src/net.ts#clientIp")]
    assert {project for project, _ in places(finder.find("third", **QUESTION, scope="others"))} == {"first", "second"}


def test_a_function_can_be_hidden_in_one_project_only(finder):
    found = finder.find("third", **QUESTION, scope="others", hide=[("first", "lib/ip.ts", "clientIp")])
    assert places(found) == [("second", "src/net.ts#clientIp")]


def test_a_private_project_is_searched_only_from_inside(finder):
    import graph

    graph.set_private("second", True)
    assert finder.find("first", **QUESTION, scope="others") == []
    assert places(finder.find("second", **QUESTION)) == [("second", "src/net.ts#clientIp")]


def test_loading_again_reads_only_what_changed(finder, projects):
    before = dict(finder.index("first").projects)
    write(projects / "second", {"src/net.ts": SLUG.replace("makeSlug", "shortTitle")})
    git(projects / "second", "commit", "-qam", "later")
    add(projects / "second", "second")
    assert finder.load(["first", "second"]) == {}
    after = finder.index("first").projects
    assert set(after) == {"first", "second"} and after["first"] is before["first"] and after["second"] is not before["second"]
    assert places(finder.find("first", "short title", names=["shortTitle"], scope="others")) == [("second", "src/net.ts#shortTitle")]


@pytest.mark.parametrize("file, content", [
    ("second.db", None), ("second.vectors.npz", None), ("second.vectors.npz", b""), ("second.vectors.npz", b"PK half a file"), ("second.db", b"no database" * 500)])
def test_a_project_that_cannot_be_loaded_is_named_and_left_out(finder, own_home, file, content):
    if content is None:
        (own_home / "dbs" / file).unlink()
    else:
        (own_home / "dbs" / file).write_bytes(content)
    assert list(finder.load(["first", "second", "third", "never-added"])) == ["second", "never-added"]
    assert places(finder.find("first", **QUESTION)) == [("first", "lib/ip.ts#clientIp")]
    assert places(finder.find("third", **QUESTION, scope="others")) == [("first", "lib/ip.ts#clientIp")]


def test_a_question_about_a_project_that_is_not_loaded_yet_keeps_the_others(projects):
    from finder import Finder

    finder = Finder(FakeEmbedder())
    for name in ("first", "second", "third"):
        assert finder.status(name)["repo"] == name
    assert set(finder.index("first").projects) == {"first", "second", "third"}


def test_the_index_of_another_project_is_refused(projects, own_home):
    from project import IndexOutdated, Project

    for ending in (".db", ".vectors.npz"):
        shutil.copy(own_home / f"dbs/first{ending}", own_home / f"dbs/second{ending}")
    with pytest.raises(IndexOutdated, match="belongs to first"):
        Project("second", FakeEmbedder.name)


def test_a_repo_that_moved_is_read_at_its_new_place(finder, projects):
    import conf
    import graph

    (projects / "second").rename(projects / "moved")
    graph.register("second", str(projects / "moved"), True, source=graph.entry("second")["source"])
    assert finder.load(["first", "second"]) == {}
    assert finder.show("second", "src/net.ts#clientIp")[0]["code"].startswith("export function clientIp")
    assert finder.index("second").projects["second"].source.root == conf.root("second")


def test_links_are_not_read_from_a_newer_index(finder, projects):
    from finder import example_call

    old = finder.index("first").projects["first"]
    symbol = old.rows[0]["id"]
    write(projects / "first", {"lib/ip.ts": SLUG, "lib/use.ts": "import { makeSlug } from './ip';\nexport const a = () => makeSlug('x');\n"})
    git(projects / "first", "add", "-A")
    git(projects / "first", "commit", "-qm", "later")
    add(projects / "first", "first")
    assert not old.is_current() and example_call(old, symbol, "") is None
    finder.load(["first"])
    new = finder.index("first").projects["first"]
    assert "lib/use.ts" in example_call(new, next(row["id"] for row in new.rows if row["name"] == "makeSlug"), "")


def test_twins_need_the_same_name_and_much_the_same_code(own_home, tmp_path):
    from finder import Finder

    same = "export function handler(request: Request) {\n  return saveOrder(request.body);\n}\n"
    other = "export function handler(event: Event) {\n  const picture = resize(event.image);\n  upload(picture);\n}\n"
    for name, code in {"one": same, "two": same, "three": other}.items():
        add(make_repo(tmp_path / name, {"a.ts": code}), name)
    finder = Finder(FakeEmbedder())
    finder.load(["one", "two", "three"])
    index = finder.index("one")
    assert [index.rows[i]["project"] for i in index.twins(0)] == ["two"]


def follow_for(monkeypatch, looks, seen, between=lambda look: None):
    """Run the server's loop for a number of looks. `between` is called before each."""
    import server

    class Stop(BaseException):
        pass

    count = iter(range(looks))

    def nap(seconds):
        look = next(count, None)
        if look is None:
            raise Stop
        between(look)

    monkeypatch.setattr(server, "time", SimpleNamespace(sleep=nap, monotonic=time.monotonic))
    with pytest.raises(Stop):
        server.follow_changes(seen=seen)


def test_a_running_server_follows_changes(finder, projects, monkeypatch, capsys):
    import server

    monkeypatch.setattr(server, "_finder", finder)

    def change(look):
        if look == 1:
            write(projects / "second", {"src/net.ts": SLUG.replace("makeSlug", "shortTitle")})
            git(projects / "second", "commit", "-qam", "later")
            add(projects / "second", "second")

    follow_for(monkeypatch, 4, server.last_change(), change)
    assert capsys.readouterr().out.count("projects loaded: 3") == 1  # once, not at every look
    assert places(finder.find("first", "short title", names=["shortTitle"], scope="others"))[0] == ("second", "src/net.ts#shortTitle")


def test_a_failed_look_does_not_stop_the_server(finder, monkeypatch, capsys):
    import server

    monkeypatch.setattr(server, "_finder", finder)
    loads = iter([OSError("disk"), None])

    def load_projects():
        problem = next(loads)
        if problem:
            raise problem

    monkeypatch.setattr(server, "load_projects", load_projects)
    follow_for(monkeypatch, 3, "something older")
    assert next(loads, "both used") == "both used" and "OSError: disk" in capsys.readouterr().err


def test_words_counted_apart_and_joined_score_like_words_counted_together():
    from bm25 import BM25, count_words, join

    documents = [Counter(text.split()) for text in ("a b b", "", "c a", "d d e a", "b c")]
    together = BM25(count_words(documents))
    joined = BM25(join([count_words(documents[:2]), count_words([]), count_words(documents[2:])]))
    for query in ({"a": 1}, {"b": 2, "d": 1}, {"unknown": 1}):
        np.testing.assert_allclose(joined.score(query), together.score(query))


def test_only_a_few_git_processes_stay_open(tmp_path):
    from source import Readers, Source

    readers, sources = Readers(limit=2), []
    for name in "abcd":
        root = make_repo(tmp_path / name, {"f.txt": f"text of {name}\n"})
        sources.append(Source(str(root), git(root, "rev-parse", "HEAD").strip(), readers))
    assert [source.lines("f.txt")[0] for source in sources] == [f"text of {name}" for name in "abcd"]
    assert len(readers._running) == 2
    assert sources[0].lines("missing.txt") == () and sources[0].lines("a\nb") == ()
    wrong = []

    def ask(source, expected):
        for _ in range(20):
            if source._read("f.txt")[0] != expected:
                wrong.append(expected)

    threads = [threading.Thread(target=ask, args=(source, f"text of {name}")) for name, source in zip("abcd" * 3, sources * 3)]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert wrong == [] and len(readers._running) <= 2
    readers.close()


def test_projects_added_at_the_same_moment_are_all_kept(own_home):
    import subprocess
    import sys

    from conftest import CODE

    script = "import sys; sys.path.insert(0, sys.argv[1]); import graph\nfor i in range(20): graph.register(f'{sys.argv[2]}{i}', '/x', True)"
    writers = [subprocess.Popen([sys.executable, "-c", script, str(CODE), name]) for name in "abcd"]
    assert [writer.wait() for writer in writers] == [0] * 4
    import conf

    assert len(conf.load()["roots"]) == len(conf.load()["preload"]) == 80


def test_the_agent_sees_both_and_knows_which_is_which(finder, monkeypatch):
    import client
    import server

    monkeypatch.setattr(server, "_finder", finder)
    monkeypatch.setattr(client, "call", lambda fn, **question: server.FUNCTIONS[fn](**question))
    text = client.find("first", **QUESTION)
    here, elsewhere = text.split("IN OTHER PROJECTS")
    assert here.startswith("IN THIS PROJECT\nMATCH: ") and "1. lib/ip.ts#clientIp" in here
    assert "cannot be imported from here" in elsewhere and "1. [second] src/net.ts#clientIp" in elsewhere
    assert "nothing found" in client.find("third", **QUESTION).split("IN OTHER PROJECTS")[0]
