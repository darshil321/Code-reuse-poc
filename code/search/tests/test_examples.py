"""Example calls come from the right index."""

import threading

import pytest

from search.examples import example_call
from search.finder import Finder
from testing.indexing import index_repo
from testing.repos import run_git, write
from testing.sample_repos.three_projects import SLUG
from testing.stand_ins.fake_embedder import FakeEmbedder


@pytest.fixture
def finder(finder_of_three):
    return finder_of_three


def test_links_are_not_read_from_a_newer_index(finder, projects):
    old = finder.index("first").projects["first"]
    symbol = old.rows[0]["id"]
    write(
        projects / "first",
        {"lib/ip.ts": SLUG, "lib/use.ts": "import { makeSlug } from './ip';\nexport const a = () => makeSlug('x');\n"},
    )
    run_git(projects / "first", "add", "-A")
    run_git(projects / "first", "commit", "-qm", "later")
    index_repo(projects / "first", "first")
    assert not old.is_current() and example_call(old, symbol, "") is None
    finder.load(["first"])
    new = finder.index("first").projects["first"]
    assert "lib/use.ts" in example_call(new, next(row["id"] for row in new.rows if row["name"] == "makeSlug"), "")


def test_threads_do_not_mix_up_their_example_calls(shop):
    index = Finder(FakeEmbedder()).index("shop")
    shop = index.projects["shop"]
    expected = {row["id"]: example_call(shop, row["id"], "") for row in index.rows}
    assert len(set(expected.values())) > 1
    wrong = []

    def ask():
        for _ in range(300):
            for symbol, call in expected.items():
                try:
                    if example_call(shop, symbol, "") != call:
                        wrong.append(symbol)
                except Exception as problem:
                    wrong.append(problem)

    threads = [threading.Thread(target=ask) for _ in range(6)]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert wrong == []
