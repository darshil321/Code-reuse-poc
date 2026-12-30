"""Search results as text, for people and agents."""

import pytest

from testing.sample_repos.three_projects import QUESTION
from tools import client
from tools.server import functions
from tools.texts.search import find_everywhere, show


def test_an_index_that_is_behind_is_mentioned():
    result = {
        "symbol": "a#b",
        "line": 1,
        "signature": "b()",
        "doc": "",
        "exported": True,
        "used_by_files": 0,
        "has_test": False,
        "package": "p",
        "example_call": None,
        "match": "weak",
    }
    assert "3 commits behind" in show([result], {"commits_behind": 3})
    assert show([]) == "nothing found"


def test_the_agent_sees_both_and_knows_which_is_which(finder, monkeypatch):
    monkeypatch.setattr(functions, "_finder", finder)
    monkeypatch.setattr(client, "call", lambda fn, **question: functions.FUNCTIONS[fn](**question))
    text = find_everywhere("first", **QUESTION)
    here, elsewhere = text.split("IN OTHER PROJECTS")
    assert here.startswith("IN THIS PROJECT\nMATCH: ") and "1. lib/ip.ts#clientIp" in here
    assert "cannot be imported from here" in elsewhere and "1. [second] src/net.ts#clientIp" in elsewhere
    assert "nothing found" in find_everywhere("third", **QUESTION).split("IN OTHER PROJECTS")[0]


@pytest.fixture
def finder(finder_of_three):
    return finder_of_three
