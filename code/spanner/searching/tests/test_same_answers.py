"""The shared index answers what the one in memory answers."""

import pytest

QUESTIONS = [
    {"todo": "format an amount", "names": ["formatPrice"], "phrases": ["price to text"]},
    {"todo": "do not hang", "names": ["withTimeout"], "draft": "return Promise.race([work, timer])"},
    {"todo": "turn a price into text"},
    {"todo": "stop waiting for a promise", "file": "src/cart/load.ts"},
]
TIMEOUT = "src/async/withTimeout.ts#withTimeout"


@pytest.mark.parametrize("question", QUESTIONS)
def test_find(finder, shared_shop, question):
    own, shared = finder.find("shop", **question), shared_shop.find("shop", **question)
    assert [one["symbol"] for one in shared[:3]] == [one["symbol"] for one in own[:3]]
    assert shared[0]["match"] == own[0]["match"]
    facts = ("line", "signature", "doc", "used_by_files", "has_test", "package", "import")
    assert [shared[0][fact] for fact in facts] == [own[0][fact] for fact in facts]


def test_show_and_take(finder, shared_shop):
    assert shared_shop.show("shop", TIMEOUT)[0]["code"] == finder.show("shop", TIMEOUT)[0]["code"]
    assert shared_shop.take("shop", "shop", TIMEOUT) == finder.take("shop", "shop", TIMEOUT)


def test_near_copy(finder, shared_shop):
    code = finder.show("shop", TIMEOUT)[0]["code"].replace("withTimeout", "waitForIt")
    copies = shared_shop.near_copy("shop", code, "typescript")
    assert copies[0] == finder.near_copy("shop", code, "typescript")[0] and copies[0][1] == TIMEOUT


@pytest.mark.parametrize("depth", [1, 2])
def test_who_uses(finder, shared_shop, depth):
    symbol = "src/money/formatPrice.ts#formatPrice"
    uses = finder.who_uses("shop", symbol, depth=depth)
    assert uses and shared_shop.who_uses("shop", symbol, depth=depth) == uses


def test_status(finder, shared_shop):
    assert shared_shop.status("shop") == finder.status("shop")
