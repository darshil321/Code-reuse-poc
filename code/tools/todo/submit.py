"""Run the checks; a to-do is done only if they pass."""

import json
import subprocess
import sys

from tools.check.check import check

TEST_TIMEOUT, SHOWN_CHARS = 300, 1200


def submit(todos, args):
    todo = todos.handed_out(args.id)
    if todo["status"] != "locked":
        sys.exit("lock a function or record none first")
    passed, messages = _check(todo, args.why)
    if passed and todo["test_command"]:
        passed, message = _test(todo["test_command"])
        messages.append(message)
    status, event = ("done", "pass") if passed else ("locked", "fail")
    todos.update(args.id, event, " | ".join(messages), tries=todo["tries"] + 1, status=status)
    print(f"{'DONE' if passed else 'NOT DONE'} {args.id}\n- " + "\n- ".join(messages))


def _check(todo, why):
    with open(todo["orig_file"]) as before, open(todo["work_file"]) as after:
        old, new = before.read(), after.read()
    hide = json.loads(todo["hide"])
    return check(todo["repo"], todo["repo_path"], old, new, todo["must_call"], hide=hide, todo_id=todo["id"], why=why)


def _test(command):
    """(passed, message)"""
    done = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=TEST_TIMEOUT)
    if done.returncode == 0:
        return True, "test passed"
    return False, "test failed:\n" + (done.stdout + done.stderr)[-SHOWN_CHARS:]
