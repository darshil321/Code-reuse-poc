"""Indexing a changed project again: only the changed files are read, and nobody can tell from the result."""
import os
import pickle
import shutil
import signal
import sqlite3
import subprocess
from types import SimpleNamespace

import build_vectors
import conf
import graph
import models
import numpy as np
import pytest
import scan
import version
from conftest import CODE, FILES, FakeEmbedder, add, git, index_home, make_repo, write
from project import indexed_commit


def content(name):
    """Everything the index says about a project, apart from the id of the run."""
    with sqlite3.connect(conf.db(name)) as connection:
        tables = {table: connection.execute(f"select * from {table}").fetchall() for table in ("repo", "component", "symbol", "edge")}
    with np.load(conf.vectors(name)) as stored:
        arrays = {key: stored[key].tolist() for key in stored.files if key != "build"}
    return tables, arrays


def vectors_made(home, monkeypatch):
    """How many vectors indexing "shop" again would make."""
    monkeypatch.setattr(models, "Embedder", FakeEmbedder)
    return build_vectors.build("shop", conf.db("shop"), str(home / "again.npz"))[1]


def commit(root, message="next"):
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)


@pytest.fixture
def shop_repo(tmp_path):
    return make_repo(tmp_path / "shop", FILES)


def change(root):
    """One of everything: a changed, a new, a renamed and a deleted file."""
    write(root, {
        "src/cart/row.ts": "import { formatPrice } from '../money/formatPrice';\nexport const cartRow = (n: number) => formatPrice(n, 'INR');\n",
        "src/cart/gift.ts": "import { cartRow } from './row';\n/** Wraps a gift. */\nexport function wrapGift() { return cartRow(1); }\n",
    })
    os.rename(root / "tools/slug.py", root / "tools/links.py")
    os.remove(root / "src/async/withTimeout.ts")
    commit(root)


def test_an_update_gives_the_same_index_as_starting_over(shop_repo, tmp_path):
    with index_home(tmp_path / "updated"):
        add(shop_repo, "shop")
        change(shop_repo)
        add(shop_repo, "shop")
        updated = content("shop")
    with index_home(tmp_path / "fresh"):
        add(shop_repo, "shop")
        assert content("shop") == updated
    names = {row[9] for row in updated[0]["symbol"]}
    assert {"wrapGift", "cartRow", "make_slug"} <= names and "withTimeout" not in names


def test_only_changed_files_are_read_again(shop_repo, own_home, monkeypatch):
    add(shop_repo, "shop")
    change(shop_repo)
    head = git(shop_repo, "rev-parse", "HEAD").strip()
    result, parsed = scan.scan("shop", head, 1)
    assert parsed == 3 and len(result["files"]) == len(FILES) - 1  # package.json is no code, one came, one went
    add(shop_repo, "shop")
    assert vectors_made(own_home, monkeypatch) == 0


def test_a_file_is_read_again_when_the_reading_changed(shop_repo, own_home, monkeypatch):
    add(shop_repo, "shop")
    head = git(shop_repo, "rev-parse", "HEAD").strip()
    assert scan.scan("shop", head, 1)[1] == 0
    monkeypatch.setattr(version, "reader", lambda: "a newer parser")
    assert scan.scan("shop", head, 1)[1] == len(FILES) - 1


def test_a_new_version_of_this_tool_makes_everything_again(shop_repo, own_home, monkeypatch):
    add(shop_repo, "shop")
    assert indexed_commit("shop", models.EMBEDDER.name) and vectors_made(own_home, monkeypatch) == 0
    add(shop_repo, "shop")
    monkeypatch.setattr(version, "maker", lambda: "a newer one")
    assert indexed_commit("shop", models.EMBEDDER.name) is None
    assert vectors_made(own_home, monkeypatch) > 0


def test_an_update_of_the_tool_during_a_run_shows(shop_repo, own_home, monkeypatch):
    """What the first step read was read by the old version, so the index must not say it is of the new one."""
    now = version.maker()
    monkeypatch.setattr(version, "maker", lambda: "before the update")
    monkeypatch.setattr(graph, "read_files", lambda name, sha: (scan.scan(name, sha, 1), monkeypatch.setattr(version, "maker", lambda: now)))
    add(shop_repo, "shop")
    assert version.maker() == now and indexed_commit("shop", models.EMBEDDER.name) is None


def test_a_repo_that_git_cannot_read_is_not_an_empty_project(shop_repo, own_home):
    tree = git(shop_repo, "rev-parse", "HEAD:src").strip()
    os.remove(shop_repo / ".git/objects" / tree[:2] / tree[2:])
    with pytest.raises(subprocess.CalledProcessError):
        add(shop_repo, "shop")
    assert conf.load()["roots"] == {}


def test_the_version_follows_the_code_and_the_parsers(tmp_path, monkeypatch):
    for file in version.READS + version.STORES:
        shutil.copy(CODE / file, tmp_path)
    monkeypatch.setattr(conf, "HERE", str(tmp_path))
    version.look_again()
    seen = [(version.reader(), version.maker())]

    def changed(what):
        what()
        assert (version.reader(), version.maker()) == seen[-1]
        version.look_again()
        seen.append((version.reader(), version.maker()))
        return seen[-1][0] != seen[-2][0], seen[-1][1] != seen[-2][1]

    assert changed(lambda: (tmp_path / "imports.py").write_text("# other")) == (False, True)
    assert changed(lambda: (tmp_path / "extract.py").write_text("# other")) == (True, True)
    newer = [SimpleNamespace(name="tree-sitter-go", version="99")]
    assert changed(lambda: monkeypatch.setattr(version.metadata, "distributions", lambda: newer)) == (True, True)
    version.look_again()


def deadly(job):
    """scan.parse_chunk with a parser that takes its process down on one kind of file, as native code can."""
    if any("deadly" in path for path, _ in job[1]):
        os.kill(os.getpid(), signal.SIGKILL)
    return scan.parse_chunk(job)


def test_a_file_that_kills_the_parser_is_left_out(shop_repo, own_home, monkeypatch):
    write(shop_repo, {"src/deadly.ts": "export const a = () => 1;\n"})
    commit(shop_repo)
    add(shop_repo, "shop")
    os.remove(conf.scan("shop"))
    real = scan.parse_chunk
    monkeypatch.setattr(scan, "parse_chunk", deadly)
    result, _ = scan.scan("shop", git(shop_repo, "rev-parse", "HEAD").strip(), 2, careful=True)
    assert [(record["path"], record["skipped"]) for record in result["failed"]] == [("src/deadly.ts", scan.CRASHED)]
    assert len(result["files"]) == len(FILES) - 1
    monkeypatch.setattr(scan, "parse_chunk", real)
    assert scan.scan("shop", git(shop_repo, "rev-parse", "HEAD").strip(), 2)[1] == 0  # not tried again


def test_a_crash_of_the_parser_is_followed_by_a_careful_run(monkeypatch):
    calls, codes = [], iter([-signal.SIGSEGV, 0, 1])

    def step(*arguments):
        calls.append(arguments[-1])
        code = next(codes)
        if code:
            raise subprocess.CalledProcessError(code, arguments)

    monkeypatch.setattr(graph, "step", step)
    graph.read_files("shop", "abc")
    assert calls[1:] == ["careful"]
    with pytest.raises(subprocess.CalledProcessError):  # an ordinary error stays one
        graph.read_files("shop", "abc")
    assert len(calls) == 3


def test_a_file_that_failed_by_accident_gets_another_try(shop_repo, own_home, monkeypatch):
    add(shop_repo, "shop")
    os.remove(conf.scan("shop"))
    head = git(shop_repo, "rev-parse", "HEAD").strip()
    with monkeypatch.context() as patch:
        patch.setattr(scan.extract, "extract", lambda path, content: 1 / 0)
        assert len(scan.scan("shop", head, 1)[0]["failed"]) == len(FILES) - 1
    result, parsed = scan.scan("shop", head, 1)
    assert parsed == len(FILES) - 1 and result["failed"] == []


@pytest.mark.parametrize("damaged", [b"", b"not a pickle", pickle.dumps({"files": []})])
def test_a_damaged_scan_or_vectors_file_only_costs_time(shop_repo, own_home, damaged):
    add(shop_repo, "shop")
    before = content("shop")
    for file in (conf.scan("shop"), conf.vectors("shop")):
        with open(file, "wb") as handle:
            handle.write(damaged)
    add(shop_repo, "shop")
    assert content("shop") == before


def test_vectors_of_another_model_are_not_kept(shop_repo, own_home, monkeypatch):
    class Other(FakeEmbedder):
        name = "another-model"

    add(shop_repo, "shop")
    monkeypatch.setattr(models, "Embedder", Other)
    functions, made = build_vectors.build("shop", conf.db("shop"), str(own_home / "again.npz"))
    assert made == functions


def test_many_files_are_parsed_by_several_processes(tmp_path, own_home):
    files = {f"src/f{i}.ts": f"export function f{i}() {{ return {i}; }}\n" for i in range(scan.FEW_FILES + 200)}
    big = {"src/big.ts": "// " + "x" * scan.MAX_FILE_BYTES, "src/empty name.ts": "export const spaced = () => 1;\n", "node_modules/a.js": "a()"}
    root = make_repo(tmp_path / "many", {**files, **big})
    add(root, "many")
    result, parsed = scan.scan("many", git(root, "rev-parse", "HEAD").strip(), 2)
    assert parsed == 0 and len(result["failed"]) == 1 and result["excluded"] == 1
    os.remove(own_home / "scans" / "many.pkl")
    again, parsed = scan.scan("many", git(root, "rev-parse", "HEAD").strip(), 2)
    assert parsed == len(files) + 2 and again == result
