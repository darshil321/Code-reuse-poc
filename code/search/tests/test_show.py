"""Reading code and its near copies from the index."""

import pytest

from search.finder import Finder
from settings import conf
from testing.indexing import index_repo
from testing.repos import make_repo, run_git
from testing.sample_repos.shop import FILES
from testing.stand_ins.fake_embedder import FakeEmbedder

TIMEOUT = "src/async/withTimeout.ts#withTimeout"


def test_near_copy_sees_a_renamed_function(finder):
    copy = FILES["src/async/withTimeout.ts"].replace("withTimeout", "raceDeadline")
    share, symbol = finder.near_copy("shop", copy, "typescript")[0]
    assert symbol == TIMEOUT and share > 0.8
    assert finder.near_copy("shop", "x", "typescript") == []


def test_show_reads_the_indexed_commit_not_the_edited_file(shop, finder):
    root, _ = shop
    path = root / "src/async/withTimeout.ts"
    before = path.read_text()
    try:
        path.write_text("// a new first line\n" * 5 + before)
        code = finder.show("shop", TIMEOUT)[0]["code"]
    finally:
        path.write_text(before)
    assert code.startswith("export async function withTimeout") and code.endswith("}")
    assert finder.show("shop", "no/such.ts#thing") == []


def test_unusual_line_ends_do_not_shift_the_code(own_home, tmp_path):
    text = (
        "export const s = 'a\u2028b\u2028c\x0c';\r\n\r\nexport function after(x: number) {\r\n  return x + 1;\r\n}\r\n"
    )
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.ts").write_bytes(text.encode())
    index_repo(make_repo(root, {}), "r")
    assert (
        Finder(FakeEmbedder()).show("r", "a.ts#after")[0]["code"]
        == "export function after(x: number) {\n  return x + 1;\n}"
    )


def test_an_unknown_repo_is_refused_before_it_becomes_a_path(finder):
    with pytest.raises(conf.UnknownRepo, match="graph.py add"):
        finder.find("../../etc", "x")


def test_status_counts_commits_made_since(shop, finder):
    root, _ = shop
    assert finder.status("shop")["commits_behind"] == 0
    run_git(root, "commit", "-q", "--allow-empty", "-m", "later")
    try:
        assert finder.status("shop")["commits_behind"] == 1
    finally:
        run_git(root, "reset", "-q", "--soft", "HEAD~1")
