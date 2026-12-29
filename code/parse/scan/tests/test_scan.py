"""Reading a repo again reads only what changed."""

import os

from parse.scan import parse_files
from parse.scan.scan import scan
from settings import conf, version
from testing.indexing import index_repo
from testing.repos import make_repo, run_git
from testing.sample_repos.changing_shop import change
from testing.sample_repos.shop import FILES


def test_only_changed_files_are_read_again(shop_repo, own_home):
    index_repo(shop_repo, "shop")
    change(shop_repo)
    head = run_git(shop_repo, "rev-parse", "HEAD").strip()
    result, parsed = scan("shop", head, 1)
    assert parsed == 3 and len(result["files"]) == len(FILES) - 1  # package.json is no code, one came, one went


def test_a_file_is_read_again_when_the_reading_changed(shop_repo, own_home, monkeypatch):
    index_repo(shop_repo, "shop")
    head = run_git(shop_repo, "rev-parse", "HEAD").strip()
    assert scan("shop", head, 1)[1] == 0
    monkeypatch.setattr(version, "reader", lambda: "a newer parser")
    assert scan("shop", head, 1)[1] == len(FILES) - 1


def test_a_file_that_failed_by_accident_gets_another_try(shop_repo, own_home, monkeypatch):
    index_repo(shop_repo, "shop")
    os.remove(conf.scan("shop"))
    head = run_git(shop_repo, "rev-parse", "HEAD").strip()
    with monkeypatch.context() as patch:
        patch.setattr(parse_files, "extract", lambda path, content: 1 / 0)
        assert len(scan("shop", head, 1)[0]["failed"]) == len(FILES) - 1
    result, parsed = scan("shop", head, 1)
    assert parsed == len(FILES) - 1 and result["failed"] == []


def test_many_files_are_parsed_by_several_processes(tmp_path, own_home):
    files = {f"src/f{i}.ts": f"export function f{i}() {{ return {i}; }}\n" for i in range(parse_files.FEW_FILES + 200)}
    big = {
        "src/big.ts": "// " + "x" * parse_files.MAX_FILE_BYTES,
        "src/empty name.ts": "export const spaced = () => 1;\n",
        "node_modules/a.js": "a()",
    }
    root = make_repo(tmp_path / "many", {**files, **big})
    index_repo(root, "many")
    result, parsed = scan("many", run_git(root, "rev-parse", "HEAD").strip(), 2)
    assert parsed == 0 and len(result["failed"]) == 1 and result["excluded"] == 1
    os.remove(own_home / "scans" / "many.pkl")
    again, parsed = scan("many", run_git(root, "rev-parse", "HEAD").strip(), 2)
    assert parsed == len(files) + 2 and again == result
