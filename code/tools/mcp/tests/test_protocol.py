"""A whole conversation with the MCP server process."""

from testing.program_fixtures import WORK_FILE
from testing.programs import ask_mcp, tool

TIMEOUT = "src/async/withTimeout.ts#withTimeout"
WAITING = """import {{ withTimeout }} from '../async/withTimeout';
export function loadCart(load: () => Promise<number>) {{
  {0}
}}
"""


def test_mcp_conversation(run, shop, work_file):
    work_file.write_text(WAITING.format("return withTimeout(load(), 500);"))
    hello, tools, found, code, checked, unknown, wrong_repo = ask_mcp(
        run,
        {"method": "initialize", "params": {}},
        {"method": "tools/list"},
        tool(
            "find_existing",
            repo="shop",
            need="do not hang",
            names=["withTimeout"],
            phrases=["stop waiting for a promise"],
        ),
        tool("show_existing", repo="shop", symbol=TIMEOUT),
        tool("check_file", path=WORK_FILE, must_call=TIMEOUT),
        {"method": "nothing"},
        tool("find_existing", repo="nope", need="x", names=["x"], phrases=["x"]),
        folder=shop[0],
    )
    assert hello["result"]["serverInfo"]["name"] == "code-graph"
    assert [item["name"] for item in tools["result"]["tools"]] == [
        "find_existing",
        "bring_here",
        "show_existing",
        "who_uses",
        "check_file",
    ]
    assert "bring_here" in hello["result"]["instructions"]
    assert (
        found["result"]["content"][0]["text"].startswith("IN THIS PROJECT\nMATCH: ")
        and TIMEOUT in found["result"]["content"][0]["text"]
    )
    assert "Promise.race" in code["result"]["content"][0]["text"]
    assert checked["result"]["content"][0]["text"].startswith("OK")
    assert unknown["error"]["code"] == -32601
    assert wrong_repo["result"]["isError"] and "not indexed" in wrong_repo["result"]["content"][0]["text"]


def test_mcp_works_out_the_project_from_the_folder(run, shop, tmp_path):
    question = tool("show_existing", symbol=TIMEOUT)
    (inside,) = ask_mcp(run, question, folder=shop[0] / "src")
    assert "Promise.race" in inside["result"]["content"][0]["text"]
    (outside,) = ask_mcp(run, question, folder=tmp_path)
    assert outside["result"]["isError"] and "not an indexed project" in outside["result"]["content"][0]["text"]
