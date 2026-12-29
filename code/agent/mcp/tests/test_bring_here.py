"""Bringing code from one project into another, the way an agent does it."""

from testing.programs import tool
from testing.sample_repos.two_clients import ASK, PLACE, STARS


def test_find_shows_the_code_and_bring_writes_it(ask, new):
    found, brought = ask(
        tool("find_existing", **ASK),
        tool(
            "bring_here",
            project="oldclient-web",
            symbol=PLACE,
            to="src/review/stars.ts",
            changes=[{"old": "~/lib/cn", "new": "@/lib/cn"}, {"old": "oldclient-stars", "new": "stars"}],
        ),
    )
    assert (
        "[oldclient-web] app/stars.ts#starRow" in found
        and "bring_here" in found
        and "numbers.ts, 3 lines (round)" in found
    )
    assert "something else under the same name: `cn` (src/lib/cn.ts)" in found
    written = (new / "src/review/stars.ts").read_text()
    assert "import { cn } from '@/lib/cn'" in written and "const FULL = 5" in written and "unrelated" not in written
    assert "oldclient" not in written and "import { round } from './numbers'" in written
    assert "Math.min" in (new / "src/review/numbers.ts").read_text() and not (new / "src/review/cn.ts").exists()
    assert (
        "- src/review/stars.ts, " in brought
        and "- src/review/numbers.ts, 3 lines (round)" in brought
        and "does not have: zod" in brought
    )


def test_its_tests_come_when_there_is_a_place_for_them(ask, new):
    found, brought = ask(
        tool("find_existing", **ASK),
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/stars.ts", tests_to="tests/stars.test.ts"),
    )
    assert "Its own tests, 4 lines" in found
    assert (
        "from '../src/stars'" in (new / "tests/stars.test.ts").read_text()
        and "tests/stars.test.ts" in brought
        and "vitest" in brought
    )


def test_a_whole_file_comes_without_a_name(ask, new):
    (brought,) = ask(tool("bring_here", project="oldclient-web", symbol="app/stars.ts", to="src/a.ts"))
    assert (
        (new / "src/a.ts").read_text() == STARS.replace("~/lib/cn", "./cn")
        and "- src/a.ts" in brought
        and "also exports" not in brought
    )


def test_two_pieces_share_the_helper_they_both_need(ask, new):
    first, second = ask(
        tool("bring_here", project="oldclient-web", symbol=PLACE, to="src/stars/row.ts"),
        tool("bring_here", project="oldclient-web", symbol="app/stars.ts", to=str(new / "src/stars/all.ts")),
    )
    assert (
        "- src/stars/numbers.ts, 3 lines (round)" in first
        and "src/stars/numbers.ts is there already with the same code" in second
    )
    assert sorted(path.name for path in (new / "src/stars").iterdir()) == ["all.ts", "cn.ts", "numbers.ts", "row.ts"]
