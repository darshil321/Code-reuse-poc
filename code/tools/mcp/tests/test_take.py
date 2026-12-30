"""What the server hands out of another project."""

import json

import pytest

from commands.privacy import set_private
from testing.indexing import index_repo
from testing.repos import run_git, write
from testing.sample_repos.two_clients import PLACE, STARS
from tools.server import functions


def test_a_private_project_cannot_be_brought(new):
    set_private("oldclient-web", True)
    with pytest.raises(LookupError, match="oldclient-web"):
        functions.FUNCTIONS["take"](repo="new", project="oldclient-web", symbol=PLACE)
    assert functions.FUNCTIONS["take"](repo="oldclient-web", project="oldclient-web", symbol=PLACE)["lines"] > 5


def test_the_answer_is_json_safe(new):
    taken = functions.FUNCTIONS["take"](repo="new", project="oldclient-web", symbol=PLACE)
    assert json.loads(json.dumps(taken)) == taken and taken["modules"] == ["zod"] and len(taken["parts"]) == 3


def test_the_history_of_the_other_project_stays_there(new, tmp_path):
    old = tmp_path / "oldclient-web"
    write(
        old,
        {
            "app/stars.ts": STARS.replace(
                "/** The stars of a review. */",
                "/**\n * Draws the stars. The board asked for it\n * after the bad week in May.\n */",
            )
        },
    )
    run_git(old, "commit", "-qam", "why")
    index_repo(old, "oldclient-web")
    functions.finder().load(["oldclient-web", "new"])
    take = functions.FUNCTIONS["take"]
    assert "/** Draws the stars. */" in take(repo="new", project="oldclient-web", symbol=PLACE)["code"]
    assert "bad week in May" in take(repo="oldclient-web", project="oldclient-web", symbol=PLACE)["code"]
