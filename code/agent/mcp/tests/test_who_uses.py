"""What the agent is told about the uses of a function."""

from agent import client
from agent.mcp import workplace
from agent.mcp.session import Session
from agent.texts.uses import MOST_PER_STEP, used_in

PRICE = "src/money/formatPrice.ts#formatPrice"


def use(file, steps=1, symbol=None, line=3):
    return {"file": file, "line": line, "symbol": symbol, "kind": "imports", "steps": steps}


def test_the_tool_asks_the_server(run, shop, monkeypatch):
    asked = {}
    monkeypatch.setattr(client, "call", lambda fn, **question: asked.update(question, fn=fn) or [])
    text = Session().run("who_uses", {"symbol": PRICE, "steps": 99, "repo": "shop"})
    assert asked == {"fn": "who_uses", "repo": "shop", "project": None, "symbol": PRICE, "depth": 4}
    assert "search the text for its name" in text


def test_uses_are_told_step_by_step():
    text = used_in(PRICE, [use("a.ts"), use("b.ts", 1, "b.ts#Cart"), use("c.ts", 2, "c.ts#Page", None)])
    assert text.splitlines() == [
        f"{PRICE} is used in 3 files.",
        "",
        "Uses it directly:",
        "- a.ts:3 imports",
        "- b.ts:3 in Cart",
        "",
        "Uses it through 1 other:",
        "- c.ts:1 in Page",
    ]


def test_a_long_list_is_cut_and_says_so():
    text = used_in(PRICE, [use(f"{number}.ts") for number in range(MOST_PER_STEP + 5)])
    assert text.endswith("- and 5 more places")


def test_a_project_that_only_the_server_knows(shop, tmp_path, monkeypatch):
    monkeypatch.setattr(workplace, "project_at", lambda folder: None)
    monkeypatch.setattr(client, "call", lambda fn, origin: "shop" if fn == "named" and origin else None)
    monkeypatch.chdir(shop[0])
    assert workplace.here() == "shop"
