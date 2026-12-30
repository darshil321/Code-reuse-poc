#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Write|Edit|MultiEdit: no code goes into a to-do's file until that to-do is locked to an
existing function (or has a recorded reason). In .claude/settings.json:
{"hooks":{"PreToolUse":[{"matcher":"Write|Edit|MultiEdit","hooks":[{"type":"command","command":"python3 /path/to/code/hook.py"}]}]}}"""

import sys

from tools.todo.gate import why_blocked

BLOCK = 2  # the exit code that tells Claude Code to stop the edit

if __name__ == "__main__":
    reason = why_blocked(sys.stdin.read())
    if reason:
        print(reason, file=sys.stderr)
        sys.exit(BLOCK)
