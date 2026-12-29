"""What bring_here does not do, and what it warns of."""

import pytest

from agent.server import functions
from testing.programs import tool
from testing.sample_repos.two_clients import PLACE


def test_code_of_this_project_is_not_copied(ask, new):
    (answer,) = ask(tool("bring_here", project="new", symbol="src/lib/cn.ts#cn", to="src/again.ts"))
    assert "import it" in answer and not (new / "src/again.ts").exists()


def test_the_name_of_the_other_client_is_pointed_out(ask):
    (brought,) = ask(tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/a.ts"))
    assert "src/a.ts line 9 names oldclient-web" in brought and "another client" in brought


def test_what_cannot_be_brought_is_explained_and_nothing_is_written(ask, new):
    answers = ask(
        tool("bring_here", project="oldclient-web", symbol="app/none.ts#x", to="src/a.ts"),
        tool("bring_here", project="oldclient-web", symbol="app/stars.ts#gone", to="src/a.ts"),
        tool("bring_here", project="nobody", symbol=PLACE, to="src/a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="../a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/card.ts"),
        tool(
            "bring_here",
            project="oldclient-web",
            symbol=PLACE,
            to="src/a.ts",
            changes=[{"old": "not in it", "new": ""}],
        ),
    )
    wanted = [
        "no file app/none.ts",
        "nothing called 'gone'",
        "nobody",
        "not a file inside this project",
        "is there already",
        "not in the code",
    ]
    assert all(text in answer for text, answer in zip(wanted, answers, strict=True)), answers
    assert not (new / "src/a.ts").exists()


def test_places_that_make_no_sense_are_refused(ask, new, tmp_path):
    same, outside, elsewhere = ask(
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/a.ts", tests_to="src/a.ts"),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="/tmp/a.ts"),
        tool("bring_here", repo="oldclient-web", project="new", symbol="src/lib/cn.ts#cn", to="src/a.ts"),
    )
    assert "same place" in same and "inside this project" in outside and "this folder is new" in elsewhere
    assert not (new / "src/a.ts").exists() and not (tmp_path / "oldclient-web/src/a.ts").exists()
    with pytest.raises(ValueError, match="from the top"):
        functions.FUNCTIONS["take"](repo="new", project="oldclient-web", symbol=PLACE, to="/abs/a.ts")
