"""No code goes into the file of a to-do until that to-do is locked to an existing function, or has a recorded reason."""

import json
import os
import sqlite3

from agent.todo.store import DATABASE

WAITING = "select id,work_file from todo where status in('open','started')"


def why_blocked(call):
    "call: what Claude Code says about the tool it is going to use, as JSON. None when it may."
    file = os.path.realpath(json.loads(call).get("tool_input", {}).get("file_path", ""))
    if not os.path.exists(DATABASE):
        return None
    waiting = sqlite3.connect(DATABASE).execute(WAITING).fetchall()
    todo = next((todo for todo, work_file in waiting if os.path.realpath(work_file) == file), None)
    if todo is None:
        return None
    return (
        f"Blocked: to-do {todo} has no lock yet. Run: todo.py find {todo} --names ... --phrases ..., "
        f"then todo.py lock {todo} path#name (or none --why)."
    )
