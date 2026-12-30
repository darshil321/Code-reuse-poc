"""Which code the agent gets to read, and when."""

import pytest

from testing.programs import tool
from testing.sample_repos.two_clients import ASK, PLACE
from tools import client
from tools.mcp import finding
from tools.mcp.finding import show_first
from tools.mcp.session import Session
from tools.server import functions


def test_code_that_was_not_shown_yet_is_shown_after_writing(ask):
    brought, again = ask(
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/a/a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/b/b.ts"),
    )
    assert "'★'.repeat" in brought and "also exports starText" in brought and "'★'.repeat" not in again


def test_results_of_the_own_project_say_how_to_import_them(ask):
    found, code = ask(
        tool(
            "find_existing",
            need="join class names",
            names=["cn", "classNames"],
            phrases=["join class names"],
            file="src/card.ts",
        ),
        tool("show_existing", symbol="src/lib/cn.ts#cn"),
    )
    assert "import { cn } from '@/lib/cn'" in found.split("IN OTHER PROJECTS")[0]
    assert "filter(Boolean)" in code


@pytest.mark.parametrize(
    "match, wanted, unwanted", [("weak", "starText", "nothing"), ("likely", "'★'.repeat", "export function starText")]
)
def test_without_a_clear_winner_the_whole_file_is_shown(new, monkeypatch, match, wanted, unwanted):
    monkeypatch.setattr(client, "call", lambda fn, **question: functions.FUNCTIONS[fn](**question))
    text = show_first(Session(), "new", {"project": "oldclient-web", "symbol": PLACE, "match": match})
    assert wanted in text and unwanted not in text and "do not type it again" in text


def test_very_long_code_is_not_sent_unasked(ask, monkeypatch, new):
    monkeypatch.setattr(finding, "MOST_LINES", dict.fromkeys(finding.MOST_LINES, 3))
    monkeypatch.setattr(client, "call", lambda fn, **question: functions.FUNCTIONS[fn](**question))
    text = Session().find_existing("new", **ASK)
    assert "lines long" in text and "'★'.repeat" not in text
