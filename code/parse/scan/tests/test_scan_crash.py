"""A file that takes the parser down."""

import os
import signal

from parse.scan import parse_files
from parse.scan.scan import scan
from settings import conf
from testing.indexing import index_repo
from testing.repos import commit, run_git, write
from testing.sample_repos.shop import FILES

REAL = parse_files.parse_chunk


def deadly(job):
    """parse_chunk with a parser that takes its process down on one kind of file, as native code can."""
    if any("deadly" in path for path, _ in job[1]):
        os.kill(os.getpid(), signal.SIGKILL)
    return REAL(job)


def test_a_file_that_kills_the_parser_is_left_out(shop_repo, own_home, monkeypatch):
    write(shop_repo, {"src/deadly.ts": "export const a = () => 1;\n"})
    commit(shop_repo)
    index_repo(shop_repo, "shop")
    os.remove(conf.scan("shop"))
    real = parse_files.parse_chunk
    monkeypatch.setattr(parse_files, "parse_chunk", deadly)
    result, _ = scan("shop", run_git(shop_repo, "rev-parse", "HEAD").strip(), 2, careful=True)
    assert [(record["path"], record["skipped"]) for record in result["failed"]] == [
        ("src/deadly.ts", parse_files.CRASHED)
    ]
    assert len(result["files"]) == len(FILES) - 1
    monkeypatch.setattr(parse_files, "parse_chunk", real)
    assert scan("shop", run_git(shop_repo, "rev-parse", "HEAD").strip(), 2)[1] == 0  # not tried again
