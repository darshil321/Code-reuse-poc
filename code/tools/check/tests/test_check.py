"""Reuse is recognised, and a copy as well."""

import pytest

from testing.program_fixtures import WORK_FILE
from testing.programs import ask_mcp, tool
from tools import client
from tools.check.check import check

TIMEOUT = "src/async/withTimeout.ts#withTimeout"


def test_check_catches_a_renamed_copy(run, shop, work_file):
    copy = (shop[0] / "src/async/withTimeout.ts").read_text().replace("withTimeout", "raceDeadline")
    work_file.write_text(copy)
    (answer,) = ask_mcp(run, tool("check_file", path=WORK_FILE), folder=shop[0])
    assert (
        answer["result"]["content"][0]["text"].startswith("NOT OK")
        and "near copy" in answer["result"]["content"][0]["text"]
    )


@pytest.mark.parametrize(
    "path, old, new, wanted",
    [
        (
            "src/cart/new.ts",
            "",
            "import { withTimeout } from '../async/withTimeout';\nexport function load() {\n  return 1;\n}\n",
            False,
        ),
        (
            "src/cart/new.ts",
            "",
            "import { withTimeout } from '../async/withTimeout';\nexport const load = () => run(withTimeout);\n",
            True,
        ),
        (
            "ui/Cart.vue",
            "<script>\n</script>\n",
            "<script>\nimport { withTimeout } from '../src/async/withTimeout';\n</script>\n",
            False,
        ),
        (
            "ui/Cart.vue",
            "<script>\n</script>\n",
            "<script>\nimport { withTimeout } from '../src/async/withTimeout';\nexport const load = () => withTimeout(go(), 5);\n</script>\n",
            True,
        ),
    ],
)
def test_importing_a_function_is_not_using_it(shop, monkeypatch, path, old, new, wanted):
    monkeypatch.setattr(client, "call", lambda *arguments, **question: [])
    passed, messages = check("shop", path, old, new, TIMEOUT)
    assert passed is wanted, messages
