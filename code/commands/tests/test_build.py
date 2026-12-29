"""The three steps, when one of them crashes or this tool changes meanwhile."""

import signal
import subprocess

import pytest

from commands import build
from indexed.state import indexed_commit
from meaning.specs import EMBEDDER
from parse.scan.scan import scan
from settings import version
from testing.indexing import index_repo


def test_an_update_of_the_tool_during_a_run_shows(shop_repo, own_home, monkeypatch):
    """What the first step read was read by the old version, so the index must not say it is of the new one."""
    now = version.maker()
    monkeypatch.setattr(version, "maker", lambda: "before the update")
    monkeypatch.setattr(
        build, "read_files", lambda name, sha: (scan(name, sha, 1), monkeypatch.setattr(version, "maker", lambda: now))
    )
    index_repo(shop_repo, "shop")
    assert version.maker() == now and indexed_commit("shop", EMBEDDER.name) is None


def test_a_crash_of_the_parser_is_followed_by_a_careful_run(monkeypatch):
    calls, codes = [], iter([-signal.SIGSEGV, 0, 1])

    def step(*arguments):
        calls.append(arguments[-1])
        code = next(codes)
        if code:
            raise subprocess.CalledProcessError(code, arguments)

    monkeypatch.setattr(build, "step", step)
    build.read_files("shop", "abc")
    assert calls[1:] == ["careful"]
    with pytest.raises(subprocess.CalledProcessError):  # an ordinary error stays one
        build.read_files("shop", "abc")
    assert len(calls) == 3
