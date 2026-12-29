"""Bringing code from one project into another, the way an agent does it."""
import json
import threading
from http.server import ThreadingHTTPServer

import pytest
import server
from conftest import FakeEmbedder, add, make_repo
from test_command_line import ask_mcp, tool

STARS = """import { z } from 'zod'
import { round } from './numbers'
import { cn } from '~/lib/cn'

const FULL = 5

/** The stars of a review. */
export function starRow(score: number) {
  return cn('oldclient-stars', z.string().parse('★'.repeat(round(score, FULL))))
}

export const unrelated = 1

export function starText(score: number) {
  return `${score} of ${FULL} stars`
}
"""
OLD = {
    "package.json": '{"name": "old", "dependencies": {"zod": "4"}}',
    "app/stars.ts": STARS,
    "app/numbers.ts": "export function round(value: number, most: number) {\n  return Math.min(most, Math.round(value))\n}\n",
    "app/stars.test.ts": "import { expect, test } from 'vitest'\nimport { starRow } from './stars'\n\ntest('stars', () => expect(starRow(1)).toBe('★'))\n",
    "app/lib/cn.ts": "export function cn(...names: string[]) {\n  return names.join(' ')\n}\n",
}
NEW = {
    "package.json": '{"name": "new"}',
    "src/lib/cn.ts": "export function cn(...parts: string[]) {\n  return parts.filter(Boolean).join(' ')\n}\n",
    "src/card.ts": "import { cn } from '@/lib/cn'\nexport function card(open: boolean) {\n  return cn('card', open ? 'open' : '')\n}\n",
}
ASK = {"need": "show a review score as stars", "names": ["starRow", "ratingStars"], "phrases": ["stars of a review"]}
PLACE = "app/stars.ts#starRow"


@pytest.fixture
def new(own_home, tmp_path, monkeypatch):
    """The folder of the new project; the old client's project is indexed next to it."""
    from finder import Finder

    for name, files in {"oldclient-web": OLD, "new": NEW}.items():
        add(make_repo(tmp_path / name, files), name)
    finder = Finder(FakeEmbedder())
    finder.load(["oldclient-web", "new"])
    monkeypatch.setattr(server, "_finder", finder)
    return tmp_path / "new"


@pytest.fixture
def ask(new, own_home, monkeypatch):
    """Send calls to a real MCP server process that works in the new project; returns the texts."""
    import os
    import subprocess
    import sys

    from conftest import CODE

    http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    environment = {**os.environ, "CODE_INDEX_PORT": str(http.server_port), "CODE_GRAPH_HOME": str(own_home)}

    def run(script, stdin="", folder=None):
        done = subprocess.run([sys.executable, str(CODE / script)], input=stdin, capture_output=True, text=True, env=environment, timeout=60, cwd=folder)
        return done.returncode, done.stdout + done.stderr

    yield lambda *calls: [answer["result"]["content"][0]["text"] for answer in ask_mcp(run, *calls, folder=new)]
    http.shutdown()
    http.server_close()


def test_find_shows_the_code_and_bring_writes_it(ask, new):
    found, brought = ask(
        tool("find_existing", **ASK),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/review/stars.ts", changes=[
            {"old": "~/lib/cn", "new": "@/lib/cn"}, {"old": "oldclient-stars", "new": "stars"}]),
    )
    assert "[oldclient-web] app/stars.ts#starRow" in found and "bring_here" in found and "numbers.ts, 3 lines (round)" in found
    assert "something else under the same name: `cn` (src/lib/cn.ts)" in found
    written = (new / "src/review/stars.ts").read_text()
    assert "import { cn } from '@/lib/cn'" in written and "const FULL = 5" in written and "unrelated" not in written
    assert "oldclient" not in written and "import { round } from './numbers'" in written
    assert "Math.min" in (new / "src/review/numbers.ts").read_text() and not (new / "src/review/cn.ts").exists()
    assert "- src/review/stars.ts, " in brought and "- src/review/numbers.ts, 3 lines (round)" in brought and "does not have: zod" in brought


def test_its_tests_come_when_there_is_a_place_for_them(ask, new):
    found, brought = ask(
        tool("find_existing", **ASK), tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/stars.ts", tests_to="tests/stars.test.ts"))
    assert "Its own tests, 4 lines" in found
    assert "from '../src/stars'" in (new / "tests/stars.test.ts").read_text() and "tests/stars.test.ts" in brought and "vitest" in brought


def test_code_of_this_project_is_not_copied(ask, new):
    answer, = ask(tool("bring_here", project="new", symbol="src/lib/cn.ts#cn", to="src/again.ts"))
    assert "import it" in answer and not (new / "src/again.ts").exists()


def test_code_that_was_not_shown_yet_is_shown_after_writing(ask):
    brought, again = ask(
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/a/a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/b/b.ts"),
    )
    assert "'★'.repeat" in brought and "also exports starText" in brought and "'★'.repeat" not in again


def test_the_name_of_the_other_client_is_pointed_out(ask):
    brought, = ask(tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/a.ts"))
    assert "src/a.ts line 9 names oldclient-web" in brought and "another client" in brought


def test_a_whole_file_comes_without_a_name(ask, new):
    brought, = ask(tool("bring_here", project="oldclient-web", symbol="app/stars.ts", to="src/a.ts"))
    assert (new / "src/a.ts").read_text() == STARS.replace("~/lib/cn", "./cn") and "- src/a.ts" in brought and "also exports" not in brought


def test_what_cannot_be_brought_is_explained_and_nothing_is_written(ask, new):
    answers = ask(
        tool("bring_here", project="oldclient-web", symbol="app/none.ts#x", to="src/a.ts"),
        tool("bring_here", project="oldclient-web", symbol="app/stars.ts#gone", to="src/a.ts"),
        tool("bring_here", project="nobody", symbol=PLACE, to="src/a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="../a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/card.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/a.ts", changes=[{"old": "not in it", "new": ""}]),
    )
    wanted = ["no file app/none.ts", "nothing called 'gone'", "nobody", "not a file inside this project", "is there already", "not in the code"]
    assert all(text in answer for text, answer in zip(wanted, answers, strict=True)), answers
    assert not (new / "src/a.ts").exists()


def test_a_private_project_cannot_be_brought(new):
    import graph

    graph.set_private("oldclient-web", True)
    with pytest.raises(LookupError, match="oldclient-web"):
        server.FUNCTIONS["take"](repo="new", project="oldclient-web", symbol=PLACE)
    assert server.FUNCTIONS["take"](repo="oldclient-web", project="oldclient-web", symbol=PLACE)["lines"] > 5


def test_results_of_the_own_project_say_how_to_import_them(ask):
    found, code = ask(
        tool("find_existing", need="join class names", names=["cn", "classNames"], phrases=["join class names"], file="src/card.ts"),
        tool("show_existing", symbol="src/lib/cn.ts#cn"),
    )
    assert "import { cn } from '@/lib/cn'" in found.split("IN OTHER PROJECTS")[0]
    assert "filter(Boolean)" in code


def test_the_answer_is_json_safe(new):
    taken = server.FUNCTIONS["take"](repo="new", project="oldclient-web", symbol=PLACE)
    assert json.loads(json.dumps(taken)) == taken and taken["modules"] == ["zod"] and len(taken["parts"]) == 3


def test_the_history_of_the_other_project_stays_there(new, tmp_path):
    from conftest import git, write

    old = tmp_path / "oldclient-web"
    write(old, {"app/stars.ts": STARS.replace("/** The stars of a review. */", "/**\n * Draws the stars. The board asked for it\n * after the bad week in May.\n */")})
    git(old, "commit", "-qam", "why")
    add(old, "oldclient-web")
    server.finder().load(["oldclient-web", "new"])
    take = server.FUNCTIONS["take"]
    assert "/** Draws the stars. */" in take(repo="new", project="oldclient-web", symbol=PLACE)["code"]
    assert "bad week in May" in take(repo="oldclient-web", project="oldclient-web", symbol=PLACE)["code"]


@pytest.mark.parametrize("match, wanted, unwanted", [("weak", "starText", "nothing"), ("likely", "'★'.repeat", "export function starText")])
def test_without_a_clear_winner_the_whole_file_is_shown(new, monkeypatch, match, wanted, unwanted):
    import mcp_server

    monkeypatch.setattr(mcp_server.client, "call", lambda fn, **question: server.FUNCTIONS[fn](**question))
    text = mcp_server.Tools()._first("new", [{"project": "oldclient-web", "symbol": PLACE, "match": match}])
    assert wanted in text and unwanted not in text and "do not type it again" in text


def test_very_long_code_is_not_sent_unasked(ask, monkeypatch, new):
    import brief
    import mcp_server

    monkeypatch.setattr(brief, "MOST_LINES", dict.fromkeys(brief.MOST_LINES, 3))
    monkeypatch.setattr(mcp_server.client, "call", lambda fn, **question: server.FUNCTIONS[fn](**question))
    text = mcp_server.Tools().find_existing("new", **ASK)
    assert "lines long" in text and "'★'.repeat" not in text


def test_two_pieces_share_the_helper_they_both_need(ask, new):
    first, second = ask(
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/stars/row.ts"),
        tool("bring_here", project="oldclient-web", symbol="app/stars.ts", to=str(new / "src/stars/all.ts")),
    )
    assert "- src/stars/numbers.ts, 3 lines (round)" in first and "src/stars/numbers.ts is there already with the same code" in second
    assert sorted(path.name for path in (new / "src/stars").iterdir()) == ["all.ts", "cn.ts", "numbers.ts", "row.ts"]


def test_places_that_make_no_sense_are_refused(ask, new, tmp_path):
    same, outside, elsewhere = ask(
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/a.ts", tests_to="src/a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="/tmp/a.ts"),
        tool("bring_here", repo="oldclient-web", project="new", symbol="src/lib/cn.ts#cn", to="src/a.ts"),
    )
    assert "same place" in same and "inside this project" in outside and "this folder is new" in elsewhere
    assert not (new / "src/a.ts").exists() and not (tmp_path / "oldclient-web/src/a.ts").exists()
    with pytest.raises(ValueError, match="from the top"):
        server.FUNCTIONS["take"](repo="new", project="oldclient-web", symbol=PLACE, to="/abs/a.ts")
