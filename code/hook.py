#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Write|Edit|MultiEdit: no code goes into a to-do's file until that to-do is locked to an existing function (or has a recorded reason).
.claude/settings.json: {"hooks":{"PreToolUse":[{"matcher":"Write|Edit|MultiEdit","hooks":[{"type":"command","command":"python3 /path/to/code/hook.py"}]}]}}"""
import sys,json,os,sqlite3
q=json.load(sys.stdin); f=os.path.realpath(q.get("tool_input",{}).get("file_path","")); db=os.environ.get("TODO_DB",os.path.dirname(os.path.abspath(__file__))+"/todo.db")
if os.path.exists(db):
    for i,w,s in sqlite3.connect(db).execute("select id,work_file,status from todo where status in('open','started')"):
        if os.path.realpath(w)==f: print(f"Blocked: to-do {i} has no lock yet. Run: todo.py find {i} --names ... --phrases ..., then todo.py lock {i} path#name (or none --why).",file=sys.stderr); sys.exit(2)
