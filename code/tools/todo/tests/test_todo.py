"""The to-do runner as an agent uses it: separate processes talking to a running server."""

import json

from testing.program_fixtures import WORK_FILE

TIMEOUT = "src/async/withTimeout.ts#withTimeout"


WAITING = """import {{ withTimeout }} from '../async/withTimeout';
export function loadCart(load: () => Promise<number>) {{
  {0}
}}
"""


REASON = "Every candidate formats money or builds rows; none of them waits for anything, even when wrapped."


def test_a_todo_goes_through_the_lock(run, shop, work_file):
    def todo(*arguments):
        return run("todo.py", *arguments)

    def hook():
        return run("hook.py", stdin=json.dumps({"tool_input": {"file_path": str(work_file)}}))

    assert (
        todo("add", "t1", "--repo", "shop", "--file", WORK_FILE, "--title", "load the cart, give up after 500 ms")[0]
        == 0
    )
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
