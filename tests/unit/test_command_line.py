"""The tools as an agent runs them: separate processes talking to a running server."""
import json
import os
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer

import pytest
import server
from conftest import CODE

TIMEOUT = "src/async/withTimeout.ts#withTimeout"
WORK_FILE = "src/cart/load.ts"
REASON = "Every candidate formats money or builds rows; none of them waits for anything, even when wrapped."
WAITING = """import {{ withTimeout }} from '../async/withTimeout';
export function loadCart(load: () => Promise<number>) {{
  {0}
}}
"""


@pytest.fixture
def run(shop, finder, monkeypatch, tmp_path):
    monkeypatch.setattr(server, "_finder", finder)
    http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    environment = {
        **os.environ, "CODE_INDEX_PORT": str(http.server_port), "CODE_GRAPH_HOME": str(shop[1]),
        "TODO_DB": str(tmp_path / "todo.db"), "TODO_SESSION": "s1",
    }

    def start(script, *arguments, stdin="", folder=None, **extra):
        done = subprocess.run([sys.executable, str(CODE / script), *arguments], input=stdin, capture_output=True,
                              text=True, env={**environment, **extra}, timeout=60, cwd=folder)
        return done.returncode, done.stdout + done.stderr

    yield start
    http.shutdown()
    http.server_close()


@pytest.fixture
def work_file(shop):
    path = shop[0] / WORK_FILE
    path.write_text("export function loadCart(load: () => Promise<number>) {\n  // TODO(t1)\n}\n")
    yield path
    path.unlink()


def ask_mcp(run, *messages, folder=None):
    lines = "".join(json.dumps({"jsonrpc": "2.0", "id": i, **message}) + "\n" for i, message in enumerate(messages))
    status, output = run("mcp_server.py", stdin="not json\n" + lines, folder=folder)
    assert status == 0, output
    return [json.loads(line) for line in output.splitlines()]


def tool(name, **arguments):
    return {"method": "tools/call", "params": {"name": name, "arguments": arguments}}


def test_mcp_conversation(run, shop, work_file):
    work_file.write_text(WAITING.format("return withTimeout(load(), 500);"))
    hello, tools, found, code, checked, unknown, wrong_repo = ask_mcp(
        run,
        {"method": "initialize", "params": {}},
        {"method": "tools/list"},
        tool("find_existing", repo="shop", need="do not hang", names=["withTimeout"], phrases=["stop waiting for a promise"]),
        tool("show_existing", repo="shop", symbol=TIMEOUT),
        tool("check_file", path=WORK_FILE, must_call=TIMEOUT),
        {"method": "nothing"},
        tool("find_existing", repo="nope", need="x", names=["x"], phrases=["x"]),
        folder=shop[0],
    )
    assert hello["result"]["serverInfo"]["name"] == "code-graph"
    assert [item["name"] for item in tools["result"]["tools"]] == ["find_existing", "bring_here", "show_existing", "check_file"]
    assert "bring_here" in hello["result"]["instructions"]
    assert found["result"]["content"][0]["text"].startswith("IN THIS PROJECT\nMATCH: ") and TIMEOUT in found["result"]["content"][0]["text"]
    assert "Promise.race" in code["result"]["content"][0]["text"]
    assert checked["result"]["content"][0]["text"].startswith("OK")
    assert unknown["error"]["code"] == -32601
    assert wrong_repo["result"]["isError"] and "not indexed" in wrong_repo["result"]["content"][0]["text"]


def test_mcp_works_out_the_project_from_the_folder(run, shop, tmp_path):
    question = tool("show_existing", symbol=TIMEOUT)
    inside, = ask_mcp(run, question, folder=shop[0] / "src")
    assert "Promise.race" in inside["result"]["content"][0]["text"]
    outside, = ask_mcp(run, question, folder=tmp_path)
    assert outside["result"]["isError"] and "not an indexed project" in outside["result"]["content"][0]["text"]


def test_find_existing_command(run, tmp_path):
    draft = tmp_path / "draft.ts"
    draft.write_text("Promise.race([promise, late])")
    status, output = run("find_existing.py", "shop", "deadline", "--names", "withTimeout", "--phrases", "stop waiting",
                         "--draft-file", str(draft))
    assert status == 0 and TIMEOUT in output
    assert "Promise.race" in run("find_existing.py", "shop", "--show", TIMEOUT)[1]
    status, output = run("find_existing.py", "nope", "x")
    assert status == 1 and "not indexed" in output and "Traceback" not in output


def test_a_todo_goes_through_the_lock(run, shop, work_file):
    def todo(*arguments):
        return run("todo.py", *arguments)

    def hook():
        return run("hook.py", stdin=json.dumps({"tool_input": {"file_path": str(work_file)}}))

    assert todo("add", "t1", "--repo", "shop", "--file", WORK_FILE, "--title", "load the cart, give up after 500 ms")[0] == 0
    assert "next first" in todo("find", "t1", "--names", "a", "--phrases", "b")[1]
    assert "TO-DO t1" in todo("next")[1]
    assert hook()[0] == 2
    assert "run find first" in todo("lock", "t1", TIMEOUT)[1]
    assert TIMEOUT in todo("find", "t1", "--names", "withTimeout", "--phrases", "stop waiting for a promise")[1]
    assert "not in the index" in todo("lock", "t1", "src/none.ts#nothing")[1]
    assert "locked" in todo("lock", "t1", TIMEOUT)[1]
    assert hook()[0] == 0

    work_file.write_text(WAITING.format("return load();"))
    assert "NOT DONE" in todo("submit", "t1")[1]
    work_file.write_text(WAITING.format("return withTimeout(load(), 500);"))
    assert todo("submit", "t1")[1].startswith("DONE t1")
    assert "ALL DONE" in todo("next")[1]


def test_no_match_needs_a_real_reason(run, work_file):
    run("todo.py", "add", "t2", "--repo", "shop", "--file", WORK_FILE, "--title", "something new")
    run("todo.py", "next")
    run("todo.py", "find", "t2", "--names", "x", "--phrases", "y")
    assert "why it cannot do the job" in run("todo.py", "none", "t2", "--why", "nope")[1]
    assert "recorded" in run("todo.py", "none", "t2", "--why", REASON)[1]
    assert "own code" in run("todo.py", "status")[1]


def test_todo_without_a_server_explains_itself(run, work_file):
    run("todo.py", "add", "t3", "--repo", "shop", "--file", WORK_FILE, "--title", "x")
    run("todo.py", "next")
    status, output = run("todo.py", "find", "t3", "--names", "a", "--phrases", "b", CODE_INDEX_PORT="1")
    assert status == 1 and "is server.py running" in output and "Traceback" not in output


def test_check_catches_a_renamed_copy(run, shop, work_file):
    copy = (shop[0] / "src/async/withTimeout.ts").read_text().replace("withTimeout", "raceDeadline")
    work_file.write_text(copy)
    answer, = ask_mcp(run, tool("check_file", path=WORK_FILE), folder=shop[0])
    assert answer["result"]["content"][0]["text"].startswith("NOT OK") and "near copy" in answer["result"]["content"][0]["text"]


@pytest.mark.parametrize("path, old, new, wanted", [
    ("src/cart/new.ts", "", "import { withTimeout } from '../async/withTimeout';\nexport function load() {\n  return 1;\n}\n", False),
    ("src/cart/new.ts", "", "import { withTimeout } from '../async/withTimeout';\nexport const load = () => run(withTimeout);\n", True),
    ("ui/Cart.vue", "<script>\n</script>\n", "<script>\nimport { withTimeout } from '../src/async/withTimeout';\n</script>\n", False),
    ("ui/Cart.vue", "<script>\n</script>\n",
     "<script>\nimport { withTimeout } from '../src/async/withTimeout';\nexport const load = () => withTimeout(go(), 5);\n</script>\n", True),
])
def test_importing_a_function_is_not_using_it(shop, monkeypatch, path, old, new, wanted):
    import check
    import client

    monkeypatch.setattr(client, "call", lambda *arguments, **question: [])
    passed, messages = check.check("shop", path, old, new, TIMEOUT)
    assert passed is wanted, messages


def test_graph_list_and_stats(run):
    assert "commits behind: 0" in run("graph.py", "list")[1]
    assert "symbols by language" in run("graph.py", "stats", "shop")[1]
    assert run("graph.py", "stats")[0] == 2
    assert "not indexed" in run("graph.py", "stats", "nope")[1]
